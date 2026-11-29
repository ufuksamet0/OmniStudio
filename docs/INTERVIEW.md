# Interview Q bank — OmniStudio

1. Why subprocess workers instead of threads? (Isolation: a crashing adapter cannot take down the API; progress streams through files; cancel = SIGKILL + workdir cleanup + reservation release — all tested.)
2. How do you avoid double-booking VRAM? (Atomic compare-and-set claim + equal-share accounting per worker; oversize models get 422 before anything is reserved — OOM is a scheduling rejection with nothing to release.)
3. Kill -9 leaks workdirs — how handled? (Daemon `finally` never runs on SIGKILL; startup sweep removes `omni-job-*` orphans by prefix. Test asserts no *new* leaks per run.)
4. Same seed → same asset: how proven? (Two identical jobs share one asset row via SHA-256 dedup; pinned benchmark reruns reproduce byte-identical output.)
5. Why did glTF fail first? (`model/gltf+json` was missing from the allowlist and had no verifier branch — the Phase 4 test caught it; fix added both plus asset.version==2.0 check.)
6. Signed URLs: threat model? (HMAC-SHA256 of id+expiry, default 15 min; path jail on serve; no asset enumeration — ids unguessable, 404 identical for missing/forbidden.)
7. Video cost breakdown? (~530 ms wall for 8 frames includes 500 ms poll granularity; adapters render in-process-Python + one FFmpeg encode — bench separates API p50 ~1.3 ms from job wall time.)
8. Why no pooled VRAM claim? (No NVML on Apple Silicon; the registry declares, the scheduler budgets shares, the UI labels it declared — pooled/cluster VRAM would be fabrication.)
9. What is honestly unverified? (Real diffusion, NVML telemetry, concurrent-load soak, Celery/Redis, S3, OIDC, multi-GB media.)
