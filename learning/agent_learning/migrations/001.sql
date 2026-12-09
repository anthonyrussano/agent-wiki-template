CREATE TABLE records (
 kind TEXT NOT NULL, id TEXT NOT NULL, project TEXT NOT NULL,
 created_at TEXT NOT NULL, body TEXT NOT NULL, sha256 TEXT NOT NULL, actor TEXT NOT NULL,
 PRIMARY KEY(kind,id)
);
CREATE TABLE record_links (
 kind TEXT NOT NULL, id TEXT NOT NULL, source_kind TEXT NOT NULL CHECK(source_kind IN ('episode','experiment')), source_id TEXT NOT NULL,
 PRIMARY KEY(kind,id), FOREIGN KEY(kind,id) REFERENCES records(kind,id),
 FOREIGN KEY(source_kind,source_id) REFERENCES records(kind,id)
);
CREATE INDEX records_project ON records(project,kind,created_at);
