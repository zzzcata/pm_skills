-- Run once in Neon SQL editor.
-- Adds the 'target_group' value to the tag_kind enum and seeds 5 tags.

ALTER TYPE tag_kind ADD VALUE IF NOT EXISTS 'target_group';

INSERT INTO tag (name, kind) VALUES
  ('Devs',         'target_group'),
  ('Stakeholder',  'target_group'),
  ('Client',       'target_group'),
  ('Sponsor',      'target_group'),
  ('Management',   'target_group')
ON CONFLICT DO NOTHING;
