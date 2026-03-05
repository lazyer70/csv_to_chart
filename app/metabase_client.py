# Metabase API: session, sync_schema, create card (question/chart)
import httpx

from app.config import (
    METABASE_BASE_URL,
    METABASE_DATABASE_ID,
    METABASE_EMAIL,
    METABASE_PASSWORD,
)

def _base() -> str:
    return METABASE_BASE_URL.rstrip("/")


def get_session() -> str:
    """Return X-Metabase-Session token."""
    if not METABASE_EMAIL or not METABASE_PASSWORD:
        raise ValueError("METABASE_EMAIL and METABASE_PASSWORD must be set")
    with httpx.Client(timeout=30.0) as client:
        r = client.post(
            f"{_base()}/api/session",
            json={"username": METABASE_EMAIL, "password": METABASE_PASSWORD},
            headers={"Content-Type": "application/json"},
        )
        r.raise_for_status()
        return r.json()["id"]


def sync_schema(database_id: str | None = None) -> None:
    """Trigger schema sync for the given database (default from config)."""
    db_id = database_id or METABASE_DATABASE_ID
    if not db_id:
        raise ValueError("METABASE_DATABASE_ID must be set (or pass database_id)")
    session = get_session()
    with httpx.Client(timeout=60.0) as client:
        r = client.post(
            f"{_base()}/api/database/{db_id}/sync_schema",
            headers={
                "Content-Type": "application/json",
                "X-Metabase-Session": session,
            },
        )
        r.raise_for_status()


def _find_table_id(session: str, database_id: str, schema: str, table_name: str) -> int | None:
    """Return Metabase table id for schema.table_name, or None if not found."""
    db_id = int(database_id)
    with httpx.Client(timeout=30.0) as client:
        r = client.get(
            f"{_base()}/api/database?include_tables=true",
            headers={"X-Metabase-Session": session},
        )
        r.raise_for_status()
        data = r.json()
    if isinstance(data, dict) and "data" in data:
        dbs = data["data"]
    else:
        dbs = data if isinstance(data, list) else []
    for db in dbs:
        if db.get("id") != db_id:
            continue
        for t in db.get("tables", []):
            if (t.get("schema") or "").lower() == (schema or "public").lower() and t.get("name") == table_name:
                return t.get("id")
    return None


def create_table_question(
    database_id: str,
    table_id: int,
    title: str,
    session: str | None = None,
) -> dict:
    """
    Create a Metabase card (question) that shows the table as a table visualization.
    Returns the card dict with 'id' and 'url' (if present).
    """
    sess = session or get_session()
    payload = {
        "name": title,
        "dataset_query": {
            "database": int(database_id),
            "type": "query",
            "query": {
                "source-table": table_id,
                "limit": 1000,
            },
        },
        "visualization_settings": {},
        "display": "table",
    }
    with httpx.Client(timeout=30.0) as client:
        r = client.post(
            f"{_base()}/api/card",
            json=payload,
            headers={
                "Content-Type": "application/json",
                "X-Metabase-Session": sess,
            },
        )
        r.raise_for_status()
        card = r.json()
    url = card.get("url") or f"{_base()}/question/{card.get('id')}"
    card["url"] = url if url.startswith("http") else f"{_base()}{url}"
    return card


def get_card_result(card_id: int | str, session: str | None = None) -> dict:
    """
    Run card query and return result. Returns {"columns": [names], "rows": [ [...] ]}.
    """
    sess = session or get_session()
    with httpx.Client(timeout=60.0) as client:
        r = client.post(
            f"{_base()}/api/card/{card_id}/query",
            json={"ignore_cache": True},
            headers={
                "Content-Type": "application/json",
                "X-Metabase-Session": sess,
            },
        )
        r.raise_for_status()
        data = r.json()
    # Response may be { "data": { "cols", "rows" } } or nested
    inner = data.get("data", data)
    if isinstance(inner, dict):
        cols = inner.get("cols", [])
        rows = inner.get("rows", [])
    else:
        cols, rows = [], []
    col_names = [c.get("name") or c.get("display_name") or f"col_{i}" for i, c in enumerate(cols)]
    return {"columns": col_names, "rows": rows}
