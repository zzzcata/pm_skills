-- Run once in Neon SQL editor for databases created before sort_order existed.
-- Skip if you applied the current schema.sql from scratch (column + UNIQUE already there).
-- Preserves list order: newest first → sort_order 1, 2, 3 …

ALTER TABLE knowledge_entry ADD COLUMN IF NOT EXISTS sort_order int;

UPDATE knowledge_entry e
SET sort_order = r.rn
FROM (
  SELECT id, ROW_NUMBER() OVER (PARTITION BY subcategory_id ORDER BY updated_at DESC) AS rn
  FROM knowledge_entry
) r
WHERE e.id = r.id;

ALTER TABLE knowledge_entry ALTER COLUMN sort_order SET NOT NULL;

DO $$ BEGIN
  ALTER TABLE knowledge_entry ADD CONSTRAINT knowledge_entry_subcategory_sort_unique
    UNIQUE (subcategory_id, sort_order);
EXCEPTION
  WHEN duplicate_object THEN NULL;
END $$;

CREATE INDEX IF NOT EXISTS idx_entry_sub_sort ON knowledge_entry (subcategory_id, sort_order);
