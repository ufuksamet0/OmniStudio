# DATA_MODEL — OmniStudio (SQLite local)

- `api_keys(id, prefix, key_hash, role, scopes, revoked, created_at)` — sha256, reveal-once.
- `audit(id, at, actor, action, ref)` — append-only.
- `models(id, name, modality, license, vram_mb, status, created_at)` + `model_revisions(model_id, rev, checksum, params, created_at)`.
- `workflows(id, name, modality, graph JSON, version, status, created_at)` — stored only after validate passes.
- `workers(id, name, capabilities JSON, vram_mb, status, last_beat, created_at)`; load = running jobs (equal-share accounting).
- `jobs(id, workflow_id, modality, model_id, spec{prompt,params} JSON, status queued|running|succeeded|failed|cancelled, failure, priority, worker_id, seed, idem UNIQUE NULL, created_at, updated_at)`.
- `job_attempts(...)` — reserved for retry accounting (single attempt in slice).
- `job_events(id, job_id, seq, type, payload JSON, at)` — seq per job, cursor pagination.
- `outputs(id, job_id, modality, asset_id, spec{verified_mime,bytes} JSON, created_at)`.
- `assets(id, sha256 UNIQUE, modality, bytes, mime, provenance JSON, refcount, created_at)` — filename is sha256.
- `benchmark_runs(id, model_id, modality, prompt, seed, status, failure, wall_ms, output_bytes, vram_reported_mb, hardware, ...)` + `benchmark_samples`.
- `plugins(id, name UNIQUE, status, ...)` + `plugin_versions(plugin_id, version, manifest JSON, ...)` PK(plugin_id, version).
- `migrations/001_init.sql` is the canonical DDL; `store._migrate` rebuilds `jobs` once for NULL-able `idem`.
