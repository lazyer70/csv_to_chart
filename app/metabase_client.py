# Metabase API: session, sync_schema, create card (question/chart), public link
import logging

import httpx

from app.config import (
    METABASE_BASE_URL,
    METABASE_DATABASE_ID,
    METABASE_EMAIL,
    METABASE_PASSWORD,
    PG_SCHEMA,
)

logger = logging.getLogger(__name__)


def _base() -> str:
    return METABASE_BASE_URL.rstrip("/")


def _ensure_public_sharing_enabled(session: str) -> None:
    """Try to enable public sharing at instance level (required for public links)."""
    try:
        with httpx.Client(timeout=10.0) as client:
            r = client.put(
                f"{_base()}/api/setting/enable-public-sharing",
                json={"value": True},
                headers={
                    "Content-Type": "application/json",
                    "X-Metabase-Session": session,
                },
            )
            if not r.is_success:
                print(f"[metabase] enable-public-sharing: {r.status_code} {r.text[:200]}")
    except Exception as e:
        print(f"[metabase] enable-public-sharing failed: {e}")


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
    """
    回傳 Metabase 中 schema.table_name 對應的 table id。
    使用 list_metabase_tables（實際呼叫 /api/database/{id}/schema/{schema_name}），
    而不是 /api/database?include_tables=true，避免新表尚未出現在舊端點的問題。
    """
    db_id = int(database_id)
    # 這裡 session 目前沒用到，但為了相容舊呼叫介面仍保留參數
    _ = session
    tables = list_metabase_tables(database_id=str(db_id), schema=schema)
    for t in tables:
        if (t.get("schema") or "").lower() == (schema or "public").lower() and t.get("name") == table_name:
            return t.get("id")
    return None


def list_metabase_tables(database_id: str | None = None, schema: str | None = None) -> list[dict]:
    """
    回傳 Metabase 中指定資料庫 + schema 的所有 table 資訊。
    使用已測試可用的端點：
      GET /api/database/{id}/schema/{schema_name}
    回傳值為該 schema 底下的表清單（table dict，至少包含 schema / name / id）。
    """
    db_id = int(database_id or METABASE_DATABASE_ID or 0)
    if not db_id:
        raise ValueError("METABASE_DATABASE_ID 未設定，請在 .env 設定")
    schema_name = (schema or PG_SCHEMA or "public")

    sess = get_session()
    with httpx.Client(timeout=30.0) as client:
        r = client.get(
            f"{_base()}/api/database/{db_id}/schema/{schema_name}",
            headers={"X-Metabase-Session": sess},
        )
        r.raise_for_status()
        data = r.json()

    # 目前此端點實測多半直接回傳 list
    if isinstance(data, list):
        return data

    return []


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


def _parse_uuid_from_response(data) -> str | None:
    """Extract public link uuid from API response (different Metabase versions may use different keys)."""
    if data is None:
        return None
    if isinstance(data, str) and len(data) > 10:
        return data.strip()
    if isinstance(data, list) and len(data) > 0:
        data = data[0]
    if not isinstance(data, dict):
        return None
    uuid = data.get("uuid") or data.get("public_uuid") or data.get("id")
    if uuid and isinstance(uuid, str) and "-" in uuid:
        return uuid
    if uuid and isinstance(uuid, str):
        return uuid
    # Some versions return the card object
    for key in ("card", "data", "value"):
        inner = data.get(key)
        if isinstance(inner, dict):
            u = inner.get("uuid") or inner.get("public_uuid") or inner.get("id")
            if u and isinstance(u, str):
                return u
    return None


def get_embed_url(card_id: int | str, session: str | None = None) -> str | None:
    """
    Enable public sharing for the card and return the public embed URL.
    Metabase: POST /api/card/:id/public_link creates link (or 409 if exists); GET to retrieve uuid.
    Returns URL like {base}/public/card/{uuid} for iframe embedding, or None on failure.
    """
    sess = session or get_session()
    _ensure_public_sharing_enabled(sess)
    with httpx.Client(timeout=15.0) as client:
        headers = {
            "Content-Type": "application/json",
            "X-Metabase-Session": sess,
        }
        r = client.post(
            f"{_base()}/api/card/{card_id}/public_link",
            json={},
            headers=headers,
        )
        resp_json = None
        try:
            resp_json = r.json()
        except Exception:
            pass
        if r.status_code == 409:
            # Already has public link; get existing uuid
            r2 = client.get(
                f"{_base()}/api/card/{card_id}/public_link",
                headers=headers,
            )
            if not r2.is_success:
                print(f"[metabase] GET public_link after 409: {r2.status_code} {r2.text[:300]}")
                return None
            try:
                resp_json = r2.json()
                print(f"[metabase] GET public_link response: {resp_json}")
                uuid = _parse_uuid_from_response(resp_json)
            except Exception as e:
                print(f"[metabase] parse GET public_link response: {e}")
                return None
        elif not r.is_success:
            print(f"[metabase] POST public_link: {r.status_code} body={r.text[:400] if r.text else ''}")
            return None
        else:
            print(f"[metabase] POST public_link response: {resp_json}")
            try:
                uuid = _parse_uuid_from_response(resp_json)
            except Exception as e:
                print(f"[metabase] parse POST public_link response: {e}")
                return None
        if not uuid:
            # Fallback: GET card and read public_uuid (some versions set it when sharing is enabled)
            try:
                r3 = client.get(
                    f"{_base()}/api/card/{card_id}",
                    headers=headers,
                )
                if r3.is_success:
                    card_body = r3.json()
                    uuid = _parse_uuid_from_response(card_body) or card_body.get("public_uuid")
                    print(f"[metabase] get_embed_url fallback from GET card: uuid={uuid}")
            except Exception as e:
                print(f"[metabase] GET card fallback failed: {e}")
            if not uuid:
                print(f"[metabase] public_link response had no uuid. Full response: {resp_json}")
                return None
        url = f"{_base()}/public/question/{uuid}"
        print(f"[metabase] get_embed_url OK: {url}")
        return url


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
