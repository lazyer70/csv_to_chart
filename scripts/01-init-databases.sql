-- 建立本方案需要的兩個資料庫
CREATE DATABASE metabase_uploads;
CREATE DATABASE metabaseappdb;

-- 以下在 metabase_uploads 執行
\connect metabase_uploads

CREATE SCHEMA IF NOT EXISTS uploads;

CREATE ROLE app_upload WITH LOGIN PASSWORD 'app_upload_password';
GRANT USAGE ON SCHEMA uploads TO app_upload;
GRANT CREATE ON SCHEMA uploads TO app_upload;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA uploads TO app_upload;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA uploads TO app_upload;
ALTER DEFAULT PRIVILEGES IN SCHEMA uploads GRANT ALL ON TABLES TO app_upload;

CREATE ROLE metabase_reader WITH LOGIN PASSWORD 'metabase_reader_password';
GRANT USAGE ON SCHEMA uploads TO metabase_reader;
-- app_upload 建立的表自動讓 metabase_reader 可讀
ALTER DEFAULT PRIVILEGES FOR ROLE app_upload IN SCHEMA uploads GRANT SELECT ON TABLES TO metabase_reader;
