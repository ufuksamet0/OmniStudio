"""SQLite store (WAL). Single node; Postgres is the queued advanced profile."""
from __future__ import annotations

import os
import sqlite3

SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS api_keys(
  id TEXT PRIMARY KEY, prefix TEXT NOT NULL, key_hash TEXT NOT NULL,
  role TEXT NOT NULL, scopes TEXT NOT NULL DEFAULT '', revoked INTEGER NOT NULL DEFAULT 0,
  created_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS audit(
  id INTEGER PRIMARY KEY AUTOINCREMENT, at INTEGER NOT NULL,
  actor TEXT NOT NULL DEFAULT '', action TEXT NOT NULL, ref TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS models(
  id TEXT PRIMARY KEY, name TEXT NOT NULL, modality TEXT NOT NULL,
  license TEXT NOT NULL DEFAULT 'unknown', vram_mb INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'available', created_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS model_revisions(
  model_id TEXT NOT NULL, rev INTEGER NOT NULL, checksum TEXT NOT NULL DEFAULT '',
  params TEXT NOT NULL DEFAULT '{}', created_at INTEGER NOT NULL,
  PRIMARY KEY(model_id, rev));
CREATE TABLE IF NOT EXISTS workflows(
  id TEXT PRIMARY KEY, name TEXT NOT NULL, modality TEXT NOT NULL,
  graph TEXT NOT NULL DEFAULT '{}', version INTEGER NOT NULL DEFAULT 1,
  status TEXT NOT NULL DEFAULT 'draft', created_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS jobs(
  id TEXT PRIMARY KEY, workflow_id TEXT NOT NULL DEFAULT '', modality TEXT NOT NULL,
  model_id TEXT NOT NULL DEFAULT '', spec TEXT NOT NULL DEFAULT '{}',
  status TEXT NOT NULL DEFAULT 'queued', failure TEXT NOT NULL DEFAULT '',
  priority INTEGER NOT NULL DEFAULT 0, worker_id TEXT NOT NULL DEFAULT '',
  seed INTEGER NOT NULL DEFAULT 0, idem TEXT NOT NULL DEFAULT '',
  created_at INTEGER NOT NULL, updated_at INTEGER NOT NULL,
  UNIQUE(idem));
CREATE TABLE IF NOT EXISTS workers(
  id TEXT PRIMARY KEY, name TEXT NOT NULL, capabilities TEXT NOT NULL DEFAULT '[]',
  vram_mb INTEGER NOT NULL DEFAULT 0, status TEXT NOT NULL DEFAULT 'active',
  last_beat INTEGER NOT NULL DEFAULT 0, created_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS job_attempts(
  id TEXT PRIMARY KEY, job_id TEXT NOT NULL, attempt INTEGER NOT NULL,
  status TEXT NOT NULL DEFAULT 'running', worker_id TEXT NOT NULL DEFAULT '',
  started_at INTEGER NOT NULL, ended_at INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS job_events(
  id INTEGER PRIMARY KEY AUTOINCREMENT, job_id TEXT NOT NULL, seq INTEGER NOT NULL,
  type TEXT NOT NULL, payload TEXT NOT NULL DEFAULT '{}', at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS outputs(
  id TEXT PRIMARY KEY, job_id TEXT NOT NULL, modality TEXT NOT NULL,
  asset_id TEXT NOT NULL DEFAULT '', spec TEXT NOT NULL DEFAULT '{}',
  created_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS assets(
  id TEXT PRIMARY KEY, sha256 TEXT NOT NULL UNIQUE, modality TEXT NOT NULL,
  bytes INTEGER NOT NULL DEFAULT 0, mime TEXT NOT NULL DEFAULT '',
  provenance TEXT NOT NULL DEFAULT '{}', refcount INTEGER NOT NULL DEFAULT 1,
  created_at INTEGER NOT NULL);
"""


def connect(data_dir: str) -> sqlite3.Connection:
    os.makedirs(data_dir, exist_ok=True)
    conn = sqlite3.connect(os.path.join(data_dir, "omni.db"), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def audit(conn: sqlite3.Connection, actor: str, action: str, ref: str = "") -> None:
    import time

    conn.execute("INSERT INTO audit(at, actor, action, ref) VALUES(?,?,?,?)",
                 (int(time.time()), actor, action, ref))
    conn.commit()
