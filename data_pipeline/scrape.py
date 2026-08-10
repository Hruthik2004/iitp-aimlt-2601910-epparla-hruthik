"""
scrape.py — Raw data extraction for the Zepto Data Pipeline module.

Source: https://books.toscrape.com — a public scraping-practice site, free,
no login, no API key, no paid tier.

Approach: scrape by CATEGORY rather than the flat "All products" catalogue,
because the category listing pages expose the category name directly (the
flat catalogue does not), which is one of the required captured fields.

We iterate through the site's categories in the order they appear in the
sidebar, fully scraping each one (including its own pagination) and
accumulating books until we've used at least 3 categories AND collected at
least 60 books, per the assignment's acceptance criteria.

For each book we capture exactly: title, price (raw, in GBP as listed),
star_rating (as text, e.g. "Three"), availability (as listed text), category.

Run:
    python scrape.py
Output:
    raw_books.csv
"""

import csv
import time
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

BASE_URL = "https://books.toscrape.com/"
OUTPUT_FILE = "raw_books.csv"
MIN_BOOKS = 60
MIN_CATEGORIES = 3


def get_categories():
    """Return a list of (category_name, category_url) from the homepage sidebar."""
    resp = requests.get(urljoin(BASE_URL, "index.html"), timeout=10)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "lxml")

    links = soup.select("div.side_categories ul li ul li a")
    categories = []
    for a in links:
        name = a.text.strip()
        url = urljoin(BASE_URL, a["href"])
        categories.append((name, url))
    return categories


def scrape_category(category_name: str, category_url: str):
    """Scrape every book across all paginated pages of one category."""
    rows = []
    url = category_url
    while url:
        resp = requests.get(url, timeout=10)
        if resp.status_code != 200:
            break
        soup = BeautifulSoup(resp.text, "lxml")

        for art in soup.select("article.product_pod"):
            title = art.h3.a["title"]
            price_raw = art.select_one(".price_color").text
            availability_raw = art.select_one(".availability").text.strip()
            rating_class = art.select_one("p.star-rating")["class"]
            rating_word = rating_class[1] if len(rating_class) > 1 else None

            rows.append(
                {
                    "title": title,
                    "price_raw": price_raw,
                    "star_rating": rating_word,
                    "availability_raw": availability_raw,
                    "category": category_name,
                }
            )

        next_link = soup.select_one("li.next a")
        url = urljoin(url, next_link["href"]) if next_link else None
        time.sleep(0.2)  # be polite to the server
    return rows


def scrape_all(min_books=MIN_BOOKS, min_categories=MIN_CATEGORIES):
    categories = get_categories()
    all_rows = []
    categories_used = 0

    for name, url in categories:
        rows = scrape_category(name, url)
        all_rows.extend(rows)
        categories_used += 1
        print(f"Scraped category '{name}': {len(rows)} books (running total: {len(all_rows)})")

        if categories_used >= min_categories and len(all_rows) >= min_books:
            break

    return all_rows


def save_csv(rows, path=OUTPUT_FILE):
    if not rows:
        print("No rows scraped.")
        return
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"Saved {len(rows)} raw rows to {path}")


if __name__ == "__main__":
    data = scrape_all()
    save_csv(data)
