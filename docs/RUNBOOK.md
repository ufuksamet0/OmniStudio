# RUNBOOK — OmniStudio

## Run
`cd services/api && DATA_DIR=/tmp/om-data .venv/bin/python -m uvicorn app.main:app --port 8092` (FFmpeg on PATH).
Compose: `infra/docker-compose.yml` (api + volume; image pins python:3.12-alpine + ffmpeg apk).

## First key
`POST /keys` once → store the reveal. Rotate: create a new key, then `DELETE /keys/{id}` on the old one (revoked immediately; the last active key is protected with 409).

## Triage
- 401/403/429/413: as documented. 422 no eligible worker: register capacity or lower VRAM.
- Job `failed`: read `failure` + events; ffmpeg-missing and timeout are explicit strings.
- Orphan workdirs after kill -9: swept on next startup (prefix `omni-job-*`).

## Backup/restore
`DATA_DIR=… RESTORE_TEST=1 OUT=… bash scripts/backup.sh` → `BACKUP_OK`. Restore = extract to fresh dir, point DATA_DIR at it, asset paths resolve (flat layout).

