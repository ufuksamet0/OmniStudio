# RTM — OmniStudio (§04 → impl → test → status)
| Keys/roles/revoke/audit | auth.py + routes | bootstrap/roles/revoke/audit tests | verified |
| Model registry + revisions | models routes | create/list tests | verified |
| DAG validate + store + import | dag.py | cycle/mismatch/unknown/comfy-report tests | verified |
| Scheduler atomic reservation | sched.eligible_workers + CAS claim | OOM-422 + priority tests | verified |
| Isolated workers + progress/cancel | adapter_run.py + _monitor | progress/cancel/timeout/orphan tests | verified |
| Deterministic adapters (4 mod) | adapters.py | determinism-dedup + verify tests | verified |
| Real FFmpeg video + ffprobe | frames_to_mp4 + probe | 1.0s MP4 + duration tests | verified |
| CAS assets + signed URLs | assets.py | dedup/download/expiry/409 tests | verified |
| Pinned benchmarks | benchplug + routes | byte-identical + VRAM-label tests | verified |
| Plugin allowlist | benchplug.check_manifest | semver/code/port/dup/403 tests | verified |
| Retention + settings | delete rules + settings route | 409/unreferenced/settings tests | verified |
| Web console (8 pages) | apps/web | tsc/build + 7 shots + a11y 0 issues | verified |
| Guardrails/secrets/backup | middleware + backup.sh | 429/413/leak + BACKUP_OK | verified |
| Bench | bench.py | bench-omni.json (API ~1.3 ms, jobs ~0.5 s) | verified |
| Diffusion/NVML/Redis/S3/OIDC | stubs/absent | — | unverified, queued |
