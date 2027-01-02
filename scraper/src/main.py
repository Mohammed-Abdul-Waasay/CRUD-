import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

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


if __name__ == "__main__":
    Fetcher().fetch(START_URL, "catalogue-page-1.html")
