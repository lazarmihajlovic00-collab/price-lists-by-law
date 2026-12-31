# Decisions

**Raw data stays text.** Loading into typed columns would either fail or silently change the values, and the mistakes are what this project measures. `price_file.py` only reads the file and notes what it had to tolerate. All judgement is in dbt.

**Repair, limit or quarantine.** A price written `1.234,50` breaks the rulebook but is clear, so it is repaired and counted. A copied unit price only limits what the row can be used for. A row without a price, barcode or date cannot be used and goes to quarantine with a reason. A test checks that published rows = used rows + quarantined rows.

**Price history is a model, not a dbt snapshot.** A dbt snapshot records changes from the day it is first run. Here the past arrives inside today's file, as monthly lists since September. So observations are collected first, and periods with the same price are derived from them.

**`fct_price_observations` cannot be rebuilt with `--full-refresh`.** Raw keeps only the newest version of each file, so a rebuild would lose the daily prices. The older versions are still in the landing zone.

**80 % of files, not all.** With 47 independent servers something is always down. Waiting for all would mean no data on most days, and no limit would let dbt run on an almost empty day.

**dbt 1.12 in its own virtual environment.** Its dependencies clash with those of Airflow, and Cosmos supports this version.

# What went wrong

**Tests ran before their tables existed.** Cosmos runs the tests of a model right after the model. A test that compares two models ran when only one was built, and the first run on an empty database failed. Such tests are now tasks of their own that wait for both models (`should_detach_multiple_parents_tests`). It never appeared on my own database, because the tables were already there from earlier runs.

**The computer stopped in the middle of a dbt run.** Airflow noticed the lost tasks after the restart, repeated them and finished the run without help. It also showed two mistakes:

- The dbt tables were `unlogged` to save time. PostgreSQL empties such tables after a crash, so Airflow could have continued with an empty table and no error. They are normal tables now.
- Several dbt tasks tried to create the same schema at the same moment, and one failed. The retry hid it. The schemas are now created during ingestion.

**An error page counted as a good file.** A server that answers with an HTML page and status 200 was counted as downloaded. The check before dbt now counts only files that really are price lists.

**The first conclusion was too strong.** I first counted every copied unit price as a mistake. The rulebook allows "piece" as the unit, and a 100 g chocolate with a price for 100 g is also correct. The rule was split in two: one says whether packages can be compared, the other whether the price contradicts its own unit.
