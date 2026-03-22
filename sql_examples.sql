-- Reference SQL (see app.py for live code).

-- --- Create subcategory -------------------------------------------------------
INSERT INTO subcategory (main_category_id, name, sort_order, created_at, updated_at)
VALUES (
  %s::uuid,
  %s,
  (SELECT COALESCE(MAX(sort_order), 0) + 1 FROM subcategory WHERE main_category_id = %s::uuid),
  now(),
  now()
);

-- --- Move up / down (swap with neighbor) --------------------------------------
-- Run the three UPDATEs in ONE transaction. On "no neighbor" (first/last), ROLLBACK — no writes.
-- Temp sort_order = -1 avoids UNIQUE(main_category_id, sort_order) conflicts mid-swap.
-- After commit: only positive sort_order values remain for real rows (except transient -1 during txn).

BEGIN;
UPDATE subcategory SET sort_order = -1, updated_at = now() WHERE id = %s;
UPDATE subcategory SET sort_order = %s, updated_at = now() WHERE id = %s;  -- neighbor id: takes current's old order
UPDATE subcategory SET sort_order = %s, updated_at = now() WHERE id = %s;  -- current id: takes neighbor's old order
COMMIT;

-- --- Search: no tag filter ----------------------------------------------------
SELECT DISTINCT e.id, e.title, e.updated_at, s.name, mc.name
FROM knowledge_entry e
JOIN subcategory s ON s.id = e.subcategory_id
JOIN main_category mc ON mc.id = s.main_category_id
WHERE (e.title ILIKE %s OR e.problem ILIKE %s)
  AND (%s::uuid IS NULL OR mc.id = %s::uuid)
  AND (%s::uuid IS NULL OR s.id = %s::uuid)
ORDER BY e.updated_at DESC;

-- --- Search: tag filter (JOIN only when tags selected; DISTINCT removes dup rows) --
SELECT DISTINCT e.id, e.title, e.updated_at, s.name AS subcategory_name, mc.name AS main_category_name
FROM knowledge_entry e
JOIN subcategory s ON s.id = e.subcategory_id
JOIN main_category mc ON mc.id = s.main_category_id
INNER JOIN knowledge_entry_tag jet ON jet.knowledge_entry_id = e.id
  AND jet.tag_id IN (%s, %s)  -- expand to match selected tag count
WHERE (e.title ILIKE %s OR e.problem ILIKE %s)
  AND (%s::uuid IS NULL OR mc.id = %s::uuid)
  AND (%s::uuid IS NULL OR s.id = %s::uuid)
ORDER BY e.updated_at DESC;
