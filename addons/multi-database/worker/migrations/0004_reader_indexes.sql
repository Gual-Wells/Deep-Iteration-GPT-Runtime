CREATE TABLE IF NOT EXISTS reader_indexes (
  resource_id TEXT PRIMARY KEY REFERENCES storage_resources(resource_id),
  sha256 TEXT NOT NULL CHECK (length(sha256)=64),
  body TEXT NOT NULL CHECK (json_valid(body))
);
