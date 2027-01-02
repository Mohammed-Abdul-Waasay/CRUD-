# The Polite Scraper

## Target classification

[Books to Scrape](https://books.toscrape.com/) is a fictional catalogue that the [site operator explicitly provides as a scraping sandbox](https://toscrape.com/). This script visits only the first three catalogue pages and their 60 linked book detail pages. It collects catalogue metadata: title, price, availability, rating, optional description, and source URLs and timestamps. This limited collection is appropriate because the site is designed for scraping practice.

One HTTPS request to `/robots.txt` returned HTTP 404: no robots file found. A missing file is not permission; the site's explicit invitation is the reason this target is appropriate.

I will not reuse this code on another site without checking its rules and terms first.
