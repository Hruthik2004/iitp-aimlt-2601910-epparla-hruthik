# /data_pipeline (25 marks)

Scrapes live catalog data, cleans it, converts currency at a fixed baseline
rate, and loads it into a normalized SQLite database that is then queried
with both SQL and pandas.

## Data source
[books.toscrape.com](https://books.toscrape.com) — a public site built
specifically for scraping practice. No login, no API key, no paid tier.

**Scoping choice:** we scrape **by category** (rather than the flat "All
products" catalogue) because category listing pages expose the category
name directly — the flat catalogue does not, and `category` is a required
field. We iterate through categories in sidebar order, fully scraping each
(including its own pagination), until at least **3 categories** and at least
**60 books** have been collected.

## Fields captured (raw)
`title`, `price` (GBP, as listed), `star_rating` (text, e.g. `"Three"`),
`availability` (as listed text), `category`.

## Cleaning decisions
- `price_raw` → `price_gbp` (float), stripped of the `£` symbol.
- `star_rating` (`"One"`…`"Five"`) → `rating` (int, 1–5).
- `availability` text → `in_stock` (bool): `True` if the text contains
  "in stock".
- Exact duplicate rows are dropped.
- Rows missing the essential `title` field are dropped (nothing meaningful
  to impute there).
- **Missing/unparseable numeric fields (`price_gbp`, `rating`) are
  median-imputed, not dropped.** Justification: on this site essentially
  every row parses cleanly, so the choice rarely matters in practice — but
  median imputation is the general policy because it's robust to outliers
  (a few very expensive/cheap books wouldn't skew it the way mean
  imputation would) and it preserves the rest of the row (title, category,
  stock status) instead of discarding a whole record over one bad field.

## Currency conversion (required, graded)
`price_gbp` → `price_inr` using the assignment's fixed, project-defined
baseline rate:

```
1 GBP = 105.50 INR
```

This is an artificial constant for this assignment, not a live or
historical market rate — it requires no API call, no network access, and no
date reference. **This fixed-rate path is what is graded.** (We did not
implement the optional keyless-currency-API stretch goal, since it's
explicitly optional/ungraded and the fixed-rate path alone must be, and is,
fully correct.)

## Database schema
Two tables sharing a primary/foreign-key relationship:
```sql
categories(category_id INTEGER PRIMARY KEY, category_name TEXT UNIQUE)

books(book_id INTEGER PRIMARY KEY, title TEXT, price_gbp REAL,
      price_inr REAL, rating INTEGER, in_stock INTEGER,
      category_id INTEGER REFERENCES categories(category_id))
```

## SQL queries (`queries.ipynb`)
Five executed queries, collectively covering `SELECT`/`WHERE`, `ORDER BY`,
`LIMIT`, `DISTINCT`, and `IN`/`BETWEEN`, plus a `JOIN`:
1. `WHERE` + `ORDER BY` + `LIMIT` — top 10 priciest books over £20.
2. `DISTINCT` — the set of ratings present.
3. `IN` — books rated 4 or 5 stars.
4. `BETWEEN` — books priced £20–£40.
5. `JOIN` — top 10 priciest books with their category name.

Two of these (queries 1 and 5) are read back with `pd.read_sql`. Query 5 (the
join) is separately reproduced with `pd.merge` on in-memory DataFrames, and
the notebook explicitly checks — and confirms — that the SQL and pandas
results agree on titles, prices, and categories.

## How to run
```bash
cd data_pipeline
pip install -r requirements.txt
python run_pipeline.py        # scrape.py -> clean.py -> load_db.py -> zepto.db
jupyter nbconvert --to notebook --execute --inplace queries.ipynb
```
Or run each pipeline stage individually:
```bash
python scrape.py     # -> raw_books.csv
python clean.py       # -> clean_books.csv
python load_db.py     # -> zepto.db
```

## Fallback / free-path note
No paid service is used anywhere in this module — books.toscrape.com is free
and open, the currency conversion uses a fixed constant (no API), and SQLite
requires no server or account.
