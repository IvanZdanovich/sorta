# Bulk COPY and related-row query counts

MULTI_ROW_STATEMENT_OR_COPY_NOT_EXECUTEMANY — Count the statements the driver really sends.
Wrong: trust `executemany` in `psycopg2`. It sends one statement per row and gains nothing, while `execute_values` ran about 85 times faster.
Check: one statement carries many rows.
Why: in `psycopg2`, `execute_values` ran about 85 times faster than `executemany`.

QUERY_COUNT_ASSERTED_FOR_RELATED_ROWS — Use Django's `assertNumQueries` or SQLAlchemy's `lazy="raise"`.
Wrong: rely on reading the code. You can miss lazy loading: it sends one query per parent row, yet reads like one query.
Check: each changed code path that loads related rows has a test asserting its query count.
