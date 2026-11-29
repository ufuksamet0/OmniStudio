# API — OmniStudio (:8092, problem-details + X-Request-ID)
| Method/Path | Auth | Codes |
|---|---|---|
| GET /healthz /readyz (ffmpeg/gpu) /metrics /settings | read (settings/metrics) / anon (health) | 200 |
| POST /keys bootstrap→owner; GET /keys (prefixes only) | manage after bootstrap | 201/200/401/403/422 |
| POST /models; GET /models (license + VRAM shown) | manage / read | 201/422 |
| POST /workflows/validate (cycle/port errors); CRUD /workflows | read / write | 200/201/422 |
| POST /workflows/import (unsupported-node report) | write | 201 |
| POST /workers; GET /workers (running_jobs); POST /workers/heartbeat | manage / read | 201/422 |
| POST /generate/{modality} (Idempotency-Key); POST /jobs (same) | write | 201/404/409/422 |
| GET /jobs?status=&limit=; GET /jobs/{id}; POST /jobs/{id}/cancel | read / write | 200/404/409 |
| GET /jobs/{id}/events?cursor=&limit= (cursor pagination) | read | 200/404 |
| GET /outputs?job_id=; GET /assets; GET /signed/{id} | read | 200/404 |
| GET /assets/{id}/download?exp=&sig= (HMAC, expiry, path jail) | signed URL | 200/403/404 |
| DELETE /assets/{id} (409 when referenced) | manage | 200/404/409 |
| POST /benchmarks (pinned run, waits); GET /benchmarks | write / read | 201/404/422/502 |
| POST /plugins/install (semver/api/ports/code checks); GET /plugins | manage / read | 201/409/422 |
Machine contract: `packages/contracts/openapi.yaml`. All errors: `{type,title,status,detail,instance}` + `X-Request-ID`; 429 carries `Retry-After: 60`.
