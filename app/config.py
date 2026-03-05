# 設定從環境變數讀取，請複製 .env.example 為 .env 並填入
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

# PostgreSQL（上傳用；App 連線請用 app_upload 帳號，見 DOCKER_SETUP 的 init SQL）
PG_HOST = os.getenv("PG_HOST", "localhost")
PG_PORT = int(os.getenv("PG_PORT", "5433"))
PG_DATABASE = os.getenv("PG_DATABASE", "metabase_uploads")
PG_SCHEMA = os.getenv("PG_SCHEMA", "uploads")
PG_APP_USER = os.getenv("PG_APP_USER", "app_upload")
PG_APP_PASSWORD = os.getenv("PG_APP_PASSWORD", "app_upload_password")

# Metabase API
METABASE_BASE_URL = os.getenv("METABASE_BASE_URL", "http://localhost:3000")
METABASE_EMAIL = os.getenv("METABASE_EMAIL", "")
METABASE_PASSWORD = os.getenv("METABASE_PASSWORD", "")
METABASE_DATABASE_ID = os.getenv("METABASE_DATABASE_ID", "")  # 在 Metabase 新增資料源後的 ID

# 上傳限制（位元組）
UPLOAD_MAX_BYTES = int(os.getenv("UPLOAD_MAX_BYTES", 50 * 1024 * 1024))  # 50MB
