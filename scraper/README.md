# The Polite Scraper

## Target classification

[Books to Scrape](https://books.toscrape.com/) is a fictional catalogue that the [site operator explicitly provides as a scraping sandbox](https://toscrape.com/). This script visits only the first three catalogue pages and their 60 linked book detail pages. It collects catalogue metadata: title, price, availability, rating, optional description, and source URLs and timestamps. This limited collection is appropriate because the site is designed for scraping practice.

One HTTPS request to `/robots.txt` returned HTTP 404: no robots file found. A missing file is not permission; the site's explicit invitation is the reason this target is appropriate.

I will not reuse this code on another site without checking its rules and terms first.

## Run

Use Python 3.10 or later. From the repository root, install the scraper's dependencies:

```sh
python -m pip install -r scraper/requirements.txt
```

Then run:

```sh
python scraper/src/main.py
```

The script writes `output/books.json`, `output/errors.json`, and `output/run-report.json` under the scraper folder. It replaces each output on rerun instead of appending records. `errors.json` records schema failures with their reasons; failed requests are logged and counted separately. A sample [books.json](output/books.json) is included in the repo.

## Record schema

| Field | Type and meaning |
| --- | --- |
| `title` | Non-empty string |
| `product_url` | Absolute HTTPS URL and unique record identifier |
| `price_text` | Original price string, such as `£51.77` |
| `price_gbp` | Non-negative number, such as `51.77` |
| `availability_text` | Original availability string |
| `rating_text` | One of `One`, `Two`, `Three`, `Four`, or `Five` |
| `description` | String or null if the page has no description |
| `source_page` | HTTPS URL of the catalogue page that linked to the book |
| `fetched_at` | UTC timestamp of the original fetch, retained on cache hits |

## Politeness and limitations

The scraper identifies itself as `FlyRankInternship-A9/1.0` with the repo URL, allows at least 500 ms between real requests, and sets an eight-second socket timeout. It only accepts HTTP 200, does not follow redirects, and retries once on a timeout or 5xx response after waiting a second. It does not retry 403 or 404. Cached HTML is reused without network requests and is never committed.

The cache does not expire automatically, so reruns may show stale prices and availability. The data is already in the server's HTML, so a browser would only add cost.

Use an official API when available. Never bypass logins, paywalls, or blocks, and collect only the fields you need.

## Verified run

This report came from a cached rerun with `python scraper/src/main.py --demo-failure`. The deliberately missing URL returned 404 once; all 60 books were still written. `pages_fetched` counts successful network fetches, so the failed request is counted only in `failed_pages`.

```json
{
  "started_at": "2027-01-02T18:24:22.038726Z",
  "duration_seconds": 4.782,
  "catalogue_pages": 3,
  "unique_book_urls": 60,
  "pages_fetched": 0,
  "cache_hits": 63,
  "valid_records": 60,
  "invalid_records": 0,
  "failed_pages": 1
}
```

A normal cached rerun produced the same 60 records and reported zero failures.
