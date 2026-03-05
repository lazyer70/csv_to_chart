# DB: create table from CSV and insert rows
import csv
import io
import re
from datetime import datetime
from typing import Any

import psycopg2
from psycopg2 import sql
from psycopg2.extras import execute_values

from app.config import (
    PG_APP_PASSWORD,
    PG_APP_USER,
    PG_DATABASE,
    PG_HOST,
    PG_PORT,
    PG_SCHEMA,
)


def _sanitize_column(name: str) -> str:
    """Turn CSV header into valid PostgreSQL identifier (lowercase, alphanumeric + underscore)."""
    s = re.sub(r"[^\w]", "_", name.strip().lower())
    s = re.sub(r"_+", "_", s).strip("_") or "col"
    return s[:63]


def _infer_type(values: list[str]) -> str:
    """Infer PostgreSQL type from non-empty string values. Scan all values so e.g. 231649.6 forces double precision."""
    has_float = False
    has_int = False
    has_date = False
    for v in values:
        if v is None or v.strip() == "":
            continue
        v = v.strip()
        try:
            f = float(v)
            if "." in v or f != int(f):
                has_float = True
            else:
                has_int = True
        except ValueError:
            for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S"):
                try:
                    datetime.strptime(v[:19], fmt)
                    has_date = True
                    break
                except (ValueError, TypeError):
                    continue
    if has_float:
        return "double precision"
    if has_int:
        return "bigint"
    if has_date:
        return "timestamp"
    return "text"


def csv_to_table(
    content: bytes,
    table_name: str,
    schema: str = PG_SCHEMA,
    max_rows: int = 1_000_000,
) -> tuple[int, list[str], list[str]]:
    """
    Parse CSV (UTF-8), create table in schema, insert rows.
    Returns (row_count, column_names, display_headers).
    display_headers: original headers for UI; duplicates get " (2)", " (3)" etc.
    """
    text = content.decode("utf-8-sig").strip()
    reader = csv.reader(io.StringIO(text))
    rows = list(reader)
    if not rows:
        raise ValueError("CSV is empty")
    headers = [str(h).strip() for h in rows[0]]
    data_rows = rows[1:]
    if len(data_rows) > max_rows:
        raise ValueError(f"Too many rows (max {max_rows})")
    col_names = [_sanitize_column(h) for h in headers]
    dup: dict[str, int] = {}
    for i, c in enumerate(col_names):
        if c in dup:
            dup[c] += 1
            col_names[i] = f"{c}_{dup[c]}"
        else:
            dup[c] = 0
    # Display headers: keep original text, add (2),(3) for duplicates
    seen: dict[str, int] = {}
    display_headers = []
    for h in headers:
        key = h or " "
        if key in seen:
            seen[key] += 1
            display_headers.append(f"{h} ({seen[key]})")
        else:
            seen[key] = 1
            display_headers.append(h)

    conn = psycopg2.connect(
        host=PG_HOST,
        port=PG_PORT,
        dbname=PG_DATABASE,
        user=PG_APP_USER,
        password=PG_APP_PASSWORD,
    )
    conn.autocommit = False
    try:
        with conn.cursor() as cur:
            cols_by_idx = []
            for i, raw_name in enumerate(col_names):
                col_values = [r[i] if i < len(r) else "" for r in data_rows]
                pg_type = _infer_type(col_values)
                cols_by_idx.append((raw_name, pg_type))
            col_defs = ", ".join(f'"{c}" {t}' for c, t in cols_by_idx)
            full_name = sql.Identifier(schema, table_name)
            cur.execute(
                sql.SQL("CREATE TABLE {} ({});").format(
                    full_name,
                    sql.SQL(col_defs),
                )
            )
            if data_rows:
                def q(s: str) -> str:
                    return '"' + s.replace('"', '""') + '"'
                insert_sql = (
                    f'INSERT INTO {q(schema)}.{q(table_name)} '
                    f'({", ".join(q(c) for c, _ in cols_by_idx)}) VALUES %s'
                )
                vals = [
                    tuple(
                        (r[i] if i < len(r) else None) for i in range(len(col_names))
                    )
                    for r in data_rows
                ]
                execute_values(cur, insert_sql, vals, page_size=1000)
        conn.commit()
        return len(data_rows), [c for c, _ in cols_by_idx], display_headers
    finally:
        conn.close()


def get_table_preview(
    schema: str,
    table_name: str,
    column_names: list[str],
    limit: int = 500,
) -> list[list[Any]]:
    """Return first `limit` rows from the table for preview (columns order as given)."""
    conn = psycopg2.connect(
        host=PG_HOST,
        port=PG_PORT,
        dbname=PG_DATABASE,
        user=PG_APP_USER,
        password=PG_APP_PASSWORD,
    )
    try:
        def q(s: str) -> str:
            return '"' + s.replace('"', '""') + '"'
        cols = ", ".join(q(c) for c in column_names)
        sql = f'SELECT {cols} FROM {q(schema)}.{q(table_name)} LIMIT {limit}'
        with conn.cursor() as cur:
            cur.execute(sql)
            return [list(row) for row in cur.fetchall()]
    finally:
        conn.close()


def get_connection():
    return psycopg2.connect(
        host=PG_HOST,
        port=PG_PORT,
        dbname=PG_DATABASE,
        user=PG_APP_USER,
        password=PG_APP_PASSWORD,
    )
