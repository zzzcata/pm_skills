-- Run once in Neon SQL editor. No migration runner.

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

DO $$ BEGIN
  CREATE TYPE tag_kind AS ENUM ('thematic', 'situative');
EXCEPTION
  WHEN duplicate_object THEN NULL;
END $$;

CREATE TABLE IF NOT EXISTS main_category (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  slug        text NOT NULL UNIQUE,
  name        text NOT NULL,
  sort_order  int  NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS subcategory (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  main_category_id uuid NOT NULL REFERENCES main_category (id) ON DELETE RESTRICT,
  name             text NOT NULL,
  sort_order       int  NOT NULL,
  created_at       timestamptz NOT NULL DEFAULT now(),
  updated_at       timestamptz NOT NULL DEFAULT now(),
  UNIQUE (main_category_id, sort_order),
  UNIQUE (main_category_id, name)
);

CREATE TABLE IF NOT EXISTS knowledge_entry (
  id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  subcategory_id      uuid NOT NULL REFERENCES subcategory (id) ON DELETE CASCADE,
  title               text NOT NULL,
  problem             text NOT NULL DEFAULT '',
  solution_approaches text NOT NULL DEFAULT '',
  link                text,
  sort_order          int  NOT NULL,
  created_at          timestamptz NOT NULL DEFAULT now(),
  updated_at          timestamptz NOT NULL DEFAULT now(),
  UNIQUE (subcategory_id, sort_order)
);

CREATE TABLE IF NOT EXISTS tag (
  id   uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name text NOT NULL,
  kind tag_kind NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS tag_kind_lower_name ON tag (kind, lower(name));

CREATE TABLE IF NOT EXISTS knowledge_entry_tag (
  knowledge_entry_id uuid NOT NULL REFERENCES knowledge_entry (id) ON DELETE CASCADE,
  tag_id             uuid NOT NULL REFERENCES tag (id) ON DELETE RESTRICT,
  PRIMARY KEY (knowledge_entry_id, tag_id)
);

CREATE INDEX IF NOT EXISTS idx_subcategory_main_sort ON subcategory (main_category_id, sort_order);
CREATE INDEX IF NOT EXISTS idx_entry_sub_sort ON knowledge_entry (subcategory_id, sort_order);
CREATE INDEX IF NOT EXISTS idx_entry_sub_updated ON knowledge_entry (subcategory_id, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_entry_tag_tag ON knowledge_entry_tag (tag_id, knowledge_entry_id);

-- Seed main categories (fixed)
INSERT INTO main_category (id, slug, name, sort_order) VALUES
  ('a0000001-0000-4000-8000-000000000001', 'scope',                  'Scope',                  1),
  ('a0000001-0000-4000-8000-000000000002', 'metrics',                'Metrics',                2),
  ('a0000001-0000-4000-8000-000000000003', 'managing-developers',    'Managing Developers',    3),
  ('a0000001-0000-4000-8000-000000000004', 'managing-stakeholders',  'Managing Stakeholders',  4),
  ('a0000001-0000-4000-8000-000000000005', 'managing-management',    'Managing Management',    5),
  ('a0000001-0000-4000-8000-000000000006', 'product-discovery',      'Product Discovery',      6),
  ('a0000001-0000-4000-8000-000000000007', 'law-policies',           'Law & Policies',         7)
ON CONFLICT (slug) DO NOTHING;

-- Seed tags (edit list to taste; not editable in UI)
INSERT INTO tag (id, name, kind) VALUES
  ('b0000001-0000-4000-8000-000000000001', 'Planning',      'thematic'),
  ('b0000001-0000-4000-8000-000000000002', 'Communication', 'thematic'),
  ('b0000001-0000-4000-8000-000000000003', 'Incident',      'situative'),
  ('b0000001-0000-4000-8000-000000000004', 'Negotiation',   'situative')
ON CONFLICT (id) DO NOTHING;
