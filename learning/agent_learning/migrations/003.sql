CREATE INDEX IF NOT EXISTS records_kind_created ON records(kind, created_at);
CREATE INDEX IF NOT EXISTS record_links_source ON record_links(source_kind, source_id);
