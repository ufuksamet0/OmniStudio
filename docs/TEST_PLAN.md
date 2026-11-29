# TEST_PLAN — OmniStudio (16 tests, all green 2026-11-29)

- Phase 1 (3): health envelope; bootstrap + roles + hashes; rate-limit 429 / body-cap 413 / security headers.
- Slice (4): DAG validate (topo order, cycle, port mismatch, comfy unsupported report); image E2E (progress, pagination, download, determinism-dedup, idempotency); no-worker/OOM 422 + nothing reserved; video cancel (freed worker, 409 re-cancel).
- Phase 3 (3): pinned benchmark (byte-identical rerun, 404 model); plugin allowlist (dup 409, code 422, port 422, member 403); retention (409 referenced, delete unreferenced, settings text).
- Phase 4 (4): 4-modality verification (Pillow/wave/ffprobe/glTF); ffmpeg-missing → failed; 2s-timeout → failed + freed + no leak; roles matrix (manage/write/read + 401/403).
- Phase 5 (2): secrets-never-leak (hashes, audit, error echo, prompt non-echo); audit trail actions.
- §08 mapped: cycle/port → DAG tests; OOM → 422+zero-running test; cancel → worker-kill test; unsupported import → report test; signed URL expiry → tamper test; license display → benchmark/model license field; no pooled VRAM → declared-only UI/API text.
- Skipped: none. External boundaries unmocked (live FFmpeg, live SQLite, real subprocesses).
