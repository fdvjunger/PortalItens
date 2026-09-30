ALTER TABLE spec_items
    ADD COLUMN IF NOT EXISTS masterlist_id bigint NULL;

CREATE INDEX IF NOT EXISTS idx_spec_items_masterlist_id
ON spec_items(masterlist_id);
