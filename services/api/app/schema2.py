"""Phase-3 schema: benchmarks, plugins."""
from __future__ import annotations

SCHEMA2 = """
CREATE TABLE IF NOT EXISTS benchmark_runs(
  id TEXT PRIMARY KEY, model_id TEXT NOT NULL DEFAULT '', modality TEXT NOT NULL,
  prompt TEXT NOT NULL DEFAULT '', seed INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'queued', failure TEXT NOT NULL DEFAULT '',
  wall_ms INTEGER NOT NULL DEFAULT 0, output_bytes INTEGER NOT NULL DEFAULT 0,
  vram_reported_mb INTEGER NOT NULL DEFAULT 0, hardware TEXT NOT NULL DEFAULT '',
  created_at INTEGER NOT NULL, updated_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS benchmark_samples(
  id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL,
  wall_ms INTEGER NOT NULL, output_bytes INTEGER NOT NULL, at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS plugins(
  id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE, status TEXT NOT NULL DEFAULT 'installed',
  created_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS plugin_versions(
  plugin_id TEXT NOT NULL, version TEXT NOT NULL, manifest TEXT NOT NULL DEFAULT '{}',
  created_at INTEGER NOT NULL, PRIMARY KEY(plugin_id, version));
"""
