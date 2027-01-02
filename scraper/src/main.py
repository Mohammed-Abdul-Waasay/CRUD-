import argparse
import json
import re
import time
from datetime import datetime, timezone
from hashlib import sha256
from http.client import HTTPException
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urldefrag, urljoin, urlsplit
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from bs4 import BeautifulSoup
from pydantic import AnyUrl, AwareDatetime, BaseModel, Field, UrlConstraints, ValidationError

START_URL = "https://books.toscrape.com/catalogue/page-1.html"
USER_AGENT = "FlyRankInternship-A9/1.0 (+https://github.com/Mohammed-Abdul-Waasay/CRUD-)"
ROOT = Path(__file__).resolve().parents[1]
HttpsUrl = Annotated[AnyUrl, UrlConstraints(allowed_schemes=["https"], host_required=True)]


def utc_time(timestamp: float) -> str:
    return datetime.fromtimestamp(timestamp, timezone.utc).isoformat().replace("+00:00", "Z")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Fetcher:
    def __init__(self):
        self.cache = ROOT / "cache"
        self.cache.mkdir(exist_ok=True)
        self.opener = build_opener(NoRedirect())
        self.last_request = None
        self.pages_fetched = 0
        self.cache_hits = 0

    def fetch(self, url: str, cache_name: str) -> tuple[bytes, str]:
        parts = urlsplit(url)
        if parts.scheme != "https" or parts.netloc != "books.toscrape.com":
            raise ValueError(f"URL outside the practice sandbox: {url}")
        path = self.cache / cache_name
        if path.exists():
            html = path.read_bytes()
            self.cache_hits += 1
            print(f"CACHE HIT {url} ({len(html)} bytes)")
            return html, utc_time(path.stat().st_mtime)

        try:
            html = self.request_html(url)
        except (HTTPError, URLError, TimeoutError) as error:
            if isinstance(error, HTTPError):
                retryable = 500 <= error.code <= 599
                error.close()
            else:
                retryable = isinstance(error, TimeoutError) or isinstance(
                    getattr(error, "reason", None), TimeoutError
                )
            if not retryable:
                raise
            print(f"RETRY {url}: {error}")
            time.sleep(1)
            html = self.request_html(url)
        path.write_bytes(html)
        self.pages_fetched += 1
        print(f"FETCH {url} ({len(html)} bytes)")
        return html, utc_time(path.stat().st_mtime)


    def request_html(self, url: str) -> bytes:
        if self.last_request is not None:
            time.sleep(max(0, 0.5 - (time.monotonic() - self.last_request)))
        self.last_request = time.monotonic()
        request = Request(url, headers={"User-Agent": USER_AGENT})
        with self.opener.open(request, timeout=8) as response:
            if response.status != 200:
                raise ValueError(f"Unexpected HTTP status {response.status}")
            return response.read()


PAGE_ERRORS = (URLError, TimeoutError, HTTPException, ValueError)


def log_failure(url: str, error: Exception) -> None:
    if isinstance(error, HTTPError):
        error.close()
    print(f"FAILED {url}: {error}")


def discover(fetcher: Fetcher) -> tuple[dict[str, str], int, int]:
    url = START_URL
    books = {}
    discovered = 0
    pages = 0
    failures = 0
    for page in range(1, 4):
        try:
            html, _ = fetcher.fetch(url, f"catalogue-page-{page}.html")
        except PAGE_ERRORS as error:
            log_failure(url, error)
            failures += 1
            break
        pages += 1
        soup = BeautifulSoup(html, "html.parser")
        for link in soup.select("article.product_pod h3 a[href]"):
            product_url = urldefrag(urljoin(url, link["href"])).url
            books.setdefault(product_url, url)
            discovered += 1
        if page < 3:
            next_link = soup.select_one("li.next a[href]")
            if next_link is None:
                log_failure(url, ValueError("Missing next catalogue link"))
                failures += 1
                break
            url = urljoin(url, next_link["href"])
    print(f"catalogue_pages={pages} discovered={discovered} unique_urls={len(books)}")
    return books, pages, failures

def text_of(element):
    return element.get_text(" ", strip=True) if element is not None else None


def extract(fetcher: Fetcher, url: str, source_page: str) -> dict:
    filename = f"book-{sha256(url.encode()).hexdigest()}.html"
    html, fetched_at = fetcher.fetch(url, filename)
    soup = BeautifulSoup(html, "html.parser", from_encoding="utf-8")
    product = soup.select_one("article.product_page")
    title = price = availability = rating = description = None
    if product is not None:
        title = text_of(product.select_one(".product_main h1"))
        price = text_of(product.select_one(".product_main .price_color"))
        availability = text_of(product.select_one(".product_main .availability"))
        stars = product.select_one(".product_main .star-rating")
        if stars is not None:
            rating = next((word for word in stars.get("class", []) if word != "star-rating"), None)
        description = text_of(product.select_one("#product_description + p"))
    return {
        "title": title,
        "product_url": url,
        "price_text": price,
        "availability_text": availability,
        "rating_text": rating,
        "description": description,
        "source_page": source_page,
        "fetched_at": fetched_at,
    }


class Book(BaseModel):
    title: str = Field(min_length=1)
    product_url: HttpsUrl
    price_text: str = Field(pattern=r"^\u00a3[0-9]+\.[0-9]{2}$")
    price_gbp: float = Field(ge=0, allow_inf_nan=False)
    availability_text: str = Field(min_length=1)
    rating_text: Literal["One", "Two", "Three", "Four", "Five"]
    description: str | None = None
    source_page: HttpsUrl
    fetched_at: AwareDatetime


def write_json(filename: str, data) -> None:
    output = ROOT / "output"
    output.mkdir(exist_ok=True)
    (output / filename).write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def validate(raw: dict) -> Book:
    price_text = raw["price_text"]
    price_gbp = float(price_text[1:]) if price_text and re.fullmatch(
        r"\u00a3[0-9]+\.[0-9]{2}", price_text
    ) else None
    return Book.model_validate({**raw, "price_gbp": price_gbp})


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect the first three Books to Scrape catalogue pages.")
    parser.add_argument("--demo-failure", action="store_true", help="Append one intentionally missing detail URL.")
    args = parser.parse_args()
    started_at = utc_time(time.time())
    started = time.monotonic()
    fetcher = Fetcher()
    books, catalogue_pages, failures = discover(fetcher)
    discovered_urls = len(books)
    if args.demo_failure:
        books[urljoin(START_URL, "flyrank-a9-missing-book_0/index.html")] = START_URL

    records = {}
    invalid = []
    for url, source in books.items():
        try:
            raw = extract(fetcher, url, source)
        except PAGE_ERRORS as error:
            log_failure(url, error)
            failures += 1
            continue
        try:
            book = validate(raw)
        except ValidationError as error:
            print(f"INVALID {url}")
            invalid.append({"record": raw, "reason": str(error)})
            continue
        records[str(book.product_url)] = book.model_dump(mode="json")

    write_json("books.json", list(records.values()))
    write_json("errors.json", invalid)
    report = {
        "started_at": started_at,
        "duration_seconds": round(time.monotonic() - started, 3),
        "catalogue_pages": catalogue_pages,
        "unique_book_urls": discovered_urls,
        "pages_fetched": fetcher.pages_fetched,
        "cache_hits": fetcher.cache_hits,
        "valid_records": len(records),
        "invalid_records": len(invalid),
        "failed_pages": failures,
    }
    write_json("run-report.json", report)
    print(json.dumps(report))


if __name__ == "__main__":
    main()
