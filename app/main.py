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
    get_embed_url,
    get_session,
    list_metabase_tables,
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
    embed_url = None
    if not (config.METABASE_DATABASE_ID and config.METABASE_EMAIL and config.METABASE_PASSWORD):
        print("[upload] Metabase 未設定（缺 METABASE_DATABASE_ID / EMAIL / PASSWORD），略過同步與圖表")
    elif config.METABASE_DATABASE_ID and config.METABASE_EMAIL and config.METABASE_PASSWORD:
        try:
            time.sleep(1)
            sync_schema()
            time.sleep(2)
            sess = get_session()
            table_id = _find_table_id(
                sess, config.METABASE_DATABASE_ID, config.PG_SCHEMA, table_name
            )
            if table_id is None:
                print(f"[upload] Metabase 同步後找不到表 schema={config.PG_SCHEMA} table={table_name}，請確認 Metabase 已新增此 DB 且已同步")
            if table_id is not None:
                card = create_table_question(
                    config.METABASE_DATABASE_ID,
                    table_id,
                    title=f"CSV: {table_name}",
                    session=sess,
                )
                question_url = card.get("url")
                card_id = card.get("id")
                if card_id is not None:
                    try:
                        embed_url = get_embed_url(card_id, session=sess)
                        print(f"[upload] card_id={card_id} embed_url={embed_url}")
                    except Exception as e:
                        print(f"[upload] get_embed_url failed: {e}")
                        logger.warning("get_embed_url failed: %s", e, exc_info=True)
            metabase_synced = True
        except Exception as e:
            print(f"[upload] Metabase sync/create card failed: {e}")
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
        "embed_url": embed_url,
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


@app.get("/api/embed-url/{card_id}")
def api_embed_url(card_id: int):
    """Return public embed URL for the Metabase card (for iframe)."""
    if not config.METABASE_EMAIL or not config.METABASE_PASSWORD:
        raise HTTPException(503, "Metabase not configured")
    try:
        url = get_embed_url(card_id)
        if not url:
            raise HTTPException(502, "無法取得嵌入連結（請確認 Metabase 已啟用公開分享）")
        return {"embed_url": url}
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("get_embed_url failed for card_id=%s: %s", card_id, e)
        raise HTTPException(502, "無法取得嵌入連結。")


@app.get("/debug/metabase-tables")
def debug_metabase_tables():
    """
    Debug 用：列出 Metabase 對目前 METABASE_DATABASE_ID 看到的所有表（schema / name / id）。
    """
    try:
        tables = list_metabase_tables()
    except ValueError as e:
        raise HTTPException(500, str(e))
    return [
        {"schema": t.get("schema"), "name": t.get("name"), "id": t.get("id")}
        for t in tables
    ]
