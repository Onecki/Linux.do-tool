from __future__ import annotations

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS daily_runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  run_date TEXT NOT NULL UNIQUE,
  planned_read_count INTEGER NOT NULL,
  actual_read_count INTEGER NOT NULL DEFAULT 0,
  planned_draft_count INTEGER NOT NULL DEFAULT 0,
  actual_draft_count INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL,
  started_at TEXT,
  finished_at TEXT,
  error_message TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS settings (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS topics (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  topic_id TEXT NOT NULL,
  title TEXT NOT NULL,
  url TEXT NOT NULL,
  category TEXT,
  excerpt TEXT,
  content TEXT,
  read_at TEXT NOT NULL,
  duration_seconds INTEGER NOT NULL,
  selected_for_draft INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_topics_read_at ON topics(read_at);
CREATE INDEX IF NOT EXISTS idx_topics_topic_id ON topics(topic_id);

CREATE TABLE IF NOT EXISTS reply_drafts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  topic_id TEXT NOT NULL,
  topic_url TEXT NOT NULL,
  draft_group_id TEXT NOT NULL,
  draft_index INTEGER NOT NULL,
  draft_text TEXT NOT NULL,
  status TEXT NOT NULL,
  feishu_message_id TEXT,
  created_at TEXT NOT NULL,
  approved_at TEXT,
  published_at TEXT,
  expired_at TEXT,
  failed_reason TEXT,
  updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_reply_drafts_status ON reply_drafts(status);
CREATE INDEX IF NOT EXISTS idx_reply_drafts_group ON reply_drafts(draft_group_id);

CREATE TABLE IF NOT EXISTS published_topics (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  topic_id TEXT NOT NULL UNIQUE,
  topic_url TEXT NOT NULL,
  draft_id INTEGER NOT NULL,
  published_text TEXT NOT NULL,
  published_at TEXT NOT NULL,
  created_at TEXT NOT NULL
);
"""

