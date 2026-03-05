#!/bin/sh
# PostgreSQL 初始化：建立兩個資料庫，以及在 metabase_uploads 建立 uploads schema 與角色
# 僅在第一次建立 volume 時執行

set -e

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" <<-EOSQL
  -- 建立上傳用資料庫
  CREATE DATABASE metabase_uploads;
  -- 建立 Metabase 應用資料庫
  CREATE DATABASE metabaseappdb;
EOSQL

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" -d metabase_uploads <<-EOSQL
  CREATE SCHEMA IF NOT EXISTS uploads;

  CREATE ROLE app_upload WITH LOGIN PASSWORD 'app_upload_password';
  GRANT USAGE ON SCHEMA uploads TO app_upload;
  GRANT CREATE ON SCHEMA uploads TO app_upload;
  GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA uploads TO app_upload;
  GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA uploads TO app_upload;
  ALTER DEFAULT PRIVILEGES IN SCHEMA uploads GRANT ALL ON TABLES TO app_upload;

  CREATE ROLE metabase_reader WITH LOGIN PASSWORD 'metabase_reader_password';
  GRANT USAGE ON SCHEMA uploads TO metabase_reader;
  ALTER DEFAULT PRIVILEGES IN SCHEMA uploads GRANT SELECT ON TABLES TO metabase_reader;
EOSQL
