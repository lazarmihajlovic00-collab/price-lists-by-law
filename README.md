# Price lists by law

Since 1 September 2026 every large retailer in Serbia has to publish its complete price list as open data, in a file format that a rulebook describes column by column (*Službeni glasnik RS*, 76/2026 and 98/2026).

This project downloads the lists every day and answers one question: **do the published files follow the rulebook, and can anyone really use them to compare prices?** The rulebook serves as the data contract. Its rules are dbt code, and every published row is checked against them.

First real run, 31 December 2026: 47 files on the national open data portal, 45 downloaded, **2.7 million rows from 43 retail chains**.

## What the data shows

![Unit price copied from the shelf price](docs/unit_price_copied.svg)

- **The format is mostly right.** 28 of 43 chains break no format rule in more than 1 % of their rows.
- **Good format is not the same as useful data.** The unit price exists so that a shopper can compare a small and a large package. In six chains it always repeats the shelf price. One of them states the unit as kg or l, so those prices are wrong. The other five mostly write "kom" (piece), which the rulebook gives as an example of a unit. They pass every format rule, and their unit prices still compare nothing. This is a gap in the rulebook, not only in the files.
- **Half of all discount prices are not discount prices.** 49 % of the filled fields break the format, mostly with a `0` where the rulebook asks for an empty field. A program that trusts the column would see almost 300,000 rows with free products.
- **About 3 % of the 13-digit barcodes have a wrong check digit**, so these products cannot be matched between chains.
- **Two chains changed their history overnight.** Every file contains frozen lists for the first day of each month, and the rulebook forbids changing them. Between two downloads a few hours apart, three files changed. In two of them a few products disappeared from all four frozen lists back to September, and one barcode was replaced in all of them. It looks as if these files are generated again every day from the current product catalogue.
- **Only 4,467 rows (0.2 %) had to be left out**: no price, no barcode or no date. Everything else could be repaired or used in part.

The chains are anonymous here ("Chain 06"). The check is automatic, package sizes are read from product names, and two retailers could not be downloaded at all. That is enough to describe the state of the data, but not to accuse anybody.

## How it works

```mermaid
flowchart LR
    P[data.gov.rs API] --> D[discover]
    D --> F[fetch<br>one task per file]
    F --> S[(S3 landing zone<br>every version, untouched)]
    S --> L[load] --> R[(PostgreSQL raw<br>everything as text)]
    L --> C{check_run<br>80 % of files usable?}
    C -- asset updated --> T[dbt staging<br>typed rows]
    T --> I[rules + quarantine]
    I --> M[scorecard, rule results,<br>price history, comparison]
```

| Part | Tool | Why it is there |
|---|---|---|
| Schedule, retries, fan-out | Airflow 3.4 | One broken server must not stop the other 46 downloads |
| Landing zone | S3 API (SeaweedFS locally) | The files are overwritten daily, so the original would be gone |
| Warehouse | PostgreSQL 17 | Enough for 3 million rows a day |
| Rules, models, tests | dbt 1.12 | Rules are readable SQL next to their description |
| One Airflow task per dbt model | Cosmos | A failed model is visible and can be repeated alone |

**Ingestion** (`dags/price_lists_ingest.py`, daily). Files that have not changed are recognised by ETag or by hash and are not loaded again. A load replaces the old rows in one transaction, so a crash leaves the previous version in place. If fewer than 80 % of the files are usable, dbt does not start.

**Transformation** (`dags/price_lists_transform.py`). Nobody schedules it: it starts when the ingestion updates the `raw_price_rows` asset. `contract_rules` holds 15 rules, 9 about format and 6 about meaning. Adding a rule means one line in the seed and one in the macro, and a test fails if they do not match.

**Price history.** Every file also contains a frozen list for the first day of each month. The history is built from these and from the daily lists. Each frozen list gets a fingerprint, and `fct_snapshot_changes` reports every list whose fingerprint changes later.

## Run it

You need Docker with about 6 GB of memory. The demo needs no internet after the build:

```bash
docker build -t price-lists-by-law:local .
demo/run_stack.sh
```

It starts ten **invented** retailers and runs two days. On the second day one server is down, one sends an HTML page instead of its file, and one rewrites a monthly list. `demo/check.py` then compares the warehouse with the expected result. GitHub Actions runs the same script.

![Second demo day in Airflow](docs/airflow_demo_day_2.png)

For the real price lists:

```bash
cp .env.example .env        # then replace the values
docker compose up -d --build
```

Open http://localhost:8080 and unpause both DAGs. A full download is about 450 MB.

Tests without Airflow need a PostgreSQL database whose name ends with `_test`:

```bash
pip install -r requirements-dev.txt
pytest
```

## Limits

- It runs on one computer in Docker. It has not been deployed to a cloud, and there is no alerting besides the Airflow interface.
- Package sizes come from product names ("JOGURT 500G"). Multipacks and unclear names are skipped, so the unit price check covers 63 % of the rows.
- A check digit shows that a barcode is wrong. It cannot show that a valid barcode belongs to another product. Products whose highest price is more than three times the lowest are therefore marked as not comparable.
- "Not downloaded" does not mean "not published". One server refuses the connection and one file is on Google Drive, which was blocked in the network where this ran.

[Decisions and what went wrong on the way](docs/DECISIONS.md)

Built with AI-assisted development (Claude Code). The price lists are open data published by the retailers.
