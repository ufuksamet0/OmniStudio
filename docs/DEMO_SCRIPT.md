# Demo script — OmniStudio (90 seconds)

Unattended: `BASE_URL=http://localhost:8092 ATLAS_KEY=… bash scripts/demo.sh` → `DEMO_OK` (`docs/evidence/phase6-demo.log`). Prereq: API on :8092, fresh DATA_DIR, FFmpeg on PATH. No paid creds, no GPU.

| t | Action | Expected |
|---|---|---|
| 0–10s | Health + key; register demo model + worker | `available` / `active` |
| 10–20s | **Core:** validate typed workflow DAG; store it; cycle rejected | `valid:true`; cycle error named |
| 20–35s | Generate image (seed 7) → poll → progress events → signed download | real PNG; same seed = same asset (CAS dedup, 1 row) |
| 35–50s | **Challenge:** cancel 400-frame video mid-flight | `cancelled`; worker freed; 409 on re-cancel |
| 50–60s | Idempotency-Key replay | same job id, `deduplicated:true` |
| 60–75s | Pinned benchmark run | `succeeded`, wall + bytes + declared VRAM |
| 75–85s | Plugin install + code-carrying manifest | installed; evil manifest → 422 |
| 85–90s | Console: studio/queue/models/fleet/assets/benchmarks/plugins/settings | 7 screenshots, real data |

Screens: `docs/screenshots/o-*.png` (7 pages, a11y 0 issues).
