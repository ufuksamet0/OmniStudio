# SRS — OmniStudio (abridged; full behaviors in code + TEST_PLAN)

F1 keys/roles: bootstrap owner, 4 scopes, reveal-once, hashed; GET list (prefixes), DELETE revoke (last-key 409).
F2 models: registry + revision + license + VRAM; 422 unknown modality.
F3 workflows: DAG validate (cycle, unknown node, port mismatch, topo order); store-only-if-valid; ComfyUI import with unsupported report.
F4 workers: register (capability allowlist), heartbeat, running count.
F5 jobs: idempotent submit, atomic reservation (compare-and-set), monitor thread + isolated subprocess, progress events (cursor), cancel (queued instant / running kill), timeout, workdir cleanup, startup orphan sweep.
F6 generate/{modality}: PNG/WAV/MP4/glTF deterministic adapters; server-side verification (Pillow/wave/ffprobe/glTF-2.0); CAS dedup; outputs carry verified_mime.
F7 assets: sha256 CAS, thumbnails best-effort, signed HMAC expiring URLs, path jail, no exec; 409 when referenced.
F8 benchmarks: pinned rerun, wall/bytes/declared-VRAM/hardware label, byte-identical proof via dedup.
F9 plugins: semver + api_version + allowlisted ports; code/remote keys → 422; dup → 409.
NFR: API p50 ~1.3 ms; rate-limit 429+Retry-After; CORS allow-list; secrets never logged; a11y 0 issues.
