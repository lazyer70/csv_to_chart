# CSV upload API + static frontend
import logging
import time
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from app import config

logger = logging.getLogger(__name__)
from app.db import csv_to_table, get_table_preview
from app.metabase_client import (
    create_table_question,
    get_card_result,
    get_session,
    sync_schema,
    _find_table_id,
)

app = FastAPI()

UPLOAD_MAX = getattr(config, "UPLOAD_MAX_BYTES", 50 * 1024 * 1024)
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


@app.get("/", response_class=HTMLResponse)
def index():
    html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
    return HTMLResponse(html)


if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.post("/api/upload")
def upload_csv(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(400, "Only CSV files are allowed")
    raw = file.file.read()
    if len(raw) > UPLOAD_MAX:
        raise HTTPException(400, f"File too large (max {UPLOAD_MAX // (1024*1024)} MB)")
    table_name = f"upload_{int(time.time())}_{hash(raw) % 10_000:04d}".replace(
        "-", "m"
    )
    try:
        row_count, columns, display_headers = csv_to_table(raw, table_name, schema=config.PG_SCHEMA)
    except Exception as e:
        logger.exception("Upload csv_to_table failed: %s", e)
        raise HTTPException(400, "上傳失敗，請檢查檔案格式或欄位內容。")
    preview_rows: list[list] = []
    try:
        preview_rows = get_table_preview(config.PG_SCHEMA, table_name, columns, limit=500)
    except Exception as e:
        logger.warning("get_table_preview failed: %s", e, exc_info=True)
    metabase_synced = False
    question_url = None
    card_id = None
    if config.METABASE_DATABASE_ID and config.METABASE_EMAIL and config.METABASE_PASSWORD:
        try:
            sync_schema()
            time.sleep(4)
            sess = get_session()
            table_id = _find_table_id(
                sess, config.METABASE_DATABASE_ID, config.PG_SCHEMA, table_name
            )
            if table_id is not None:
                card = create_table_question(
                    config.METABASE_DATABASE_ID,
                    table_id,
                    title=f"CSV: {table_name}",
                    session=sess,
                )
                question_url = card.get("url")
                card_id = card.get("id")
            metabase_synced = True
        except Exception as e:
            logger.warning("Metabase sync/create card failed: %s", e, exc_info=True)
    return {
        "table_name": table_name,
        "schema": config.PG_SCHEMA,
        "row_count": row_count,
        "columns": columns,
        "display_headers": display_headers,
        "preview_rows": preview_rows,
        "metabase_synced": metabase_synced,
        "metabase_url": config.METABASE_BASE_URL.rstrip("/") if metabase_synced else None,
        "question_url": question_url,
        "card_id": card_id,
    }


@app.get("/api/card-result/{card_id}")
def card_result(card_id: int):
    """Return Metabase card query result for embedding chart/table on our page."""
    if not config.METABASE_EMAIL or not config.METABASE_PASSWORD:
        raise HTTPException(503, "Metabase not configured")
    try:
        return get_card_result(card_id)
    except Exception as e:
        logger.exception("get_card_result failed for card_id=%s: %s", card_id, e)
        raise HTTPException(502, "無法取得圖表資料。")
