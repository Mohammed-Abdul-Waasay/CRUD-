import json
import time
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from urllib.parse import urldefrag, urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from bs4 import BeautifulSoup

START_URL = "https://books.toscrape.com/catalogue/page-1.html"
USER_AGENT = "FlyRankInternship-A9/1.0 (+https://github.com/Mohammed-Abdul-Waasay/CRUD-)"
ROOT = Path(__file__).resolve().parents[1]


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

        if self.last_request is not None:
            time.sleep(max(0, 0.5 - (time.monotonic() - self.last_request)))
        self.last_request = time.monotonic()
        request = Request(url, headers={"User-Agent": USER_AGENT})
        with self.opener.open(request, timeout=8) as response:
            if response.status != 200:
                raise ValueError(f"Unexpected HTTP status {response.status}")
            html = response.read()
        path.write_bytes(html)
        self.pages_fetched += 1
        print(f"FETCH {url} ({len(html)} bytes)")
        return html, utc_time(path.stat().st_mtime)


def discover(fetcher: Fetcher) -> dict[str, str]:
    url = START_URL
    books = {}
    discovered = 0
    for page in range(1, 4):
        html, _ = fetcher.fetch(url, f"catalogue-page-{page}.html")
        soup = BeautifulSoup(html, "html.parser")
        for link in soup.select("article.product_pod h3 a[href]"):
            product_url = urldefrag(urljoin(url, link["href"])).url
            books.setdefault(product_url, url)
            discovered += 1
        if page < 3:
            next_link = soup.select_one("li.next a[href]")
            if next_link is None:
                raise ValueError(f"No next catalogue link on {url}")
            url = urljoin(url, next_link["href"])
    print(f"catalogue_pages=3 discovered={discovered} unique_urls={len(books)}")
    return books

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
            rating = next((word for word in stars["class"] if word != "star-rating"), None)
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


if __name__ == "__main__":
    fetcher = Fetcher()
    books = discover(fetcher)
    records = [extract(fetcher, url, source_page) for url, source_page in books.items()]
    if records:
        print(json.dumps(records[0], indent=2))
    print(f"detail_pages={len(records)}")
