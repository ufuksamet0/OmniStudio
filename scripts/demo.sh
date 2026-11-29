#!/bin/bash
# OmniStudio Phase 2 E2E (<3 min): model+worker → workflow validate → generate image → events → signed download → ffprobe → cancel video → idempotency.
set -euo pipefail
BASE="${BASE_URL:-http://localhost:8092}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
echo "== health =="; curl -sf "$BASE/healthz"; echo
KEY_JSON=$(curl -sf -X POST "$BASE/keys" -H 'Content-Type: application/json' -d '{"name":"demo-owner"}' || true)
KEY=$(echo "$KEY_JSON" | python3 -c "import sys,json;print(json.load(sys.stdin).get('api_key',''))" 2>/dev/null || true)
if [ -z "${KEY:-}" ]; then echo "(keys exist — set ATLAS_KEY)"; KEY="${ATLAS_KEY:?set ATLAS_KEY}"; fi
H=(-H "X-API-Key: $KEY" -H 'Content-Type: application/json')
echo "== model+worker =="
MID=$(curl -sf -X POST "$BASE/models" "${H[@]}" -d '{"name":"demo-img","modality":"image","license":"demo","vram_mb":2000}' | python3 -c "import sys,json;print(json.load(sys.stdin)['id'])"); echo "model=$MID"
WID=$(curl -sf -X POST "$BASE/workers" "${H[@]}" -d '{"name":"gpu0","capabilities":["image","video","audio","model3d"],"vram_mb":8000}' | python3 -c "import sys,json;print(json.load(sys.stdin)['id'])"); echo "worker=$WID"
echo "== workflow validate =="
GRAPH=$(cat "$ROOT/fixtures/workflow.json")
VAL=$(curl -sf -X POST "$BASE/workflows/validate" "${H[@]}" -d "{\"name\":\"w\",\"modality\":\"image\",\"graph\":$GRAPH}"); echo "$VAL" | head -c 200; echo
echo "$VAL" | grep -q '"valid":true' || { echo "FAIL: workflow invalid"; exit 1; }
WF=$(curl -sf -X POST "$BASE/workflows" "${H[@]}" -d "{\"name\":\"w\",\"modality\":\"image\",\"graph\":$GRAPH}" | python3 -c "import sys,json;print(json.load(sys.stdin)['id'])")
BAD=$(curl -sf -X POST "$BASE/workflows/validate" "${H[@]}" -d '{"name":"x","modality":"image","graph":{"nodes":[{"id":"a","type":"upscale"},{"id":"b","type":"upscale"}],"edges":[{"from":"a","to":"b","port":"image"},{"from":"b","to":"a","port":"image"}]}}')
echo "$BAD" | grep -q cycle || { echo "FAIL: cycle not detected"; exit 1; }
echo "cycle rejected ok"
echo "== generate image =="
JOB=$(curl -sf -X POST "$BASE/generate/image" "${H[@]}" -d "{\"model_id\":\"$MID\",\"prompt\":\"red circle\",\"seed\":7,\"params\":{\"width\":256,\"height\":256}}"); echo "$JOB" | head -c 200; echo
JID=$(echo "$JOB" | python3 -c "import sys,json;print(json.load(sys.stdin)['id'])")
for i in $(seq 1 60); do ST=$(curl -sf "$BASE/jobs/$JID" "${H[@]}" | python3 -c "import sys,json;print(json.load(sys.stdin)['status'])"); [ "$ST" = succeeded ] && break; [ "$ST" = failed ] && { echo "FAIL: job failed"; curl -sf "$BASE/jobs/$JID/events" "${H[@]}"; exit 1; }; sleep 1; done
[ "$ST" = succeeded ] || { echo "FAIL: job stuck in $ST"; exit 1; }
echo "job succeeded"
EV=$(curl -sf "$BASE/jobs/$JID/events" "${H[@]}"); echo "$EV" | head -c 300; echo
echo "$EV" | grep -q progress || { echo "FAIL: no progress events"; exit 1; }
AID=$(curl -sf "$BASE/assets" "${H[@]}" | python3 -c "import sys,json;print(json.load(sys.stdin)['data'][0]['id'])")
URL=$(curl -sf "$BASE/signed/$AID" "${H[@]}" | python3 -c "import sys,json;print(json.load(sys.stdin)['url'])")
curl -sf -o /tmp/omni-out.png "$BASE$URL"; ls -l /tmp/omni-out.png
file /tmp/omni-out.png | grep -q PNG || { echo "FAIL: not a PNG"; exit 1; }
echo "== determinism: same seed → same asset =="
JOB2=$(curl -sf -X POST "$BASE/generate/image" "${H[@]}" -d "{\"model_id\":\"$MID\",\"prompt\":\"red circle\",\"seed\":7,\"params\":{\"width\":256,\"height\":256}}" | python3 -c "import sys,json;print(json.load(sys.stdin)['id'])")
for i in $(seq 1 60); do ST2=$(curl -sf "$BASE/jobs/$JOB2" "${H[@]}" | python3 -c "import sys,json;print(json.load(sys.stdin)['status'])"); [ "$ST2" = succeeded ] && break; sleep 1; done
N_ASSETS=$(curl -sf "$BASE/assets" "${H[@]}" | python3 -c "import sys,json;print(len(json.load(sys.stdin)['data']))")
[ "$N_ASSETS" = 1 ] || { echo "FAIL: dedup broken ($N_ASSETS assets)"; exit 1; }
echo "dedup ok (1 asset for 2 identical jobs)"
echo "== cancel running video =="
VID=$(curl -sf -X POST "$BASE/generate/video" "${H[@]}" -d "{\"model_id\":\"$MID\",\"prompt\":\"pan\",\"seed\":3,\"params\":{\"frames\":400,\"fps\":8}}" | python3 -c "import sys,json;print(json.load(sys.stdin)['id'])")
sleep 2
curl -sf -X POST "$BASE/jobs/$VID/cancel" "${H[@]}" | grep -q cancelled || { echo "FAIL: cancel rejected"; exit 1; }
sleep 2
VS=$(curl -sf "$BASE/jobs/$VID" "${H[@]}" | python3 -c "import sys,json;print(json.load(sys.stdin)['status'])")
[ "$VS" = cancelled ] || { echo "FAIL: video job $VS"; exit 1; }
echo "cancel ok"
echo "== idempotency =="
I1=$(curl -sf -X POST "$BASE/generate/audio" "${H[@]}" -H 'Idempotency-Key: demo-1' -d '{"prompt":"tone","seed":1}' | python3 -c "import sys,json;print(json.load(sys.stdin)['id'])")
I2=$(curl -sf -X POST "$BASE/generate/audio" "${H[@]}" -H 'Idempotency-Key: demo-1' -d '{"prompt":"tone","seed":1}' | python3 -c "import sys,json;print(json.load(sys.stdin)['id'])")
[ "$I1" = "$I2" ] || { echo "FAIL: idempotency"; exit 1; }
echo "== benchmark =="
BENCH=$(curl -sf -X POST "$BASE/benchmarks" "${H[@]}" -d "{\"modality\":\"image\",\"model_id\":\"$MID\",\"prompt\":\"red circle\",\"seed\":7,\"params\":{\"width\":256,\"height\":256}}"); echo "$BENCH" | head -c 300; echo
echo "$BENCH" | grep -q '"status":"succeeded"' || { echo "FAIL: benchmark"; exit 1; }
echo "== plugin install =="
PLG=$(curl -sf -X POST "$BASE/plugins/install" "${H[@]}" -d '{"manifest":{"name":"upscaler-x","version":"1.0.0","api_version":"1","ports":[{"name":"image","type":"image"}]}}'); echo "$PLG" | head -c 200; echo
echo "$PLG" | grep -q installed || { echo "FAIL: plugin"; exit 1; }
EVIL=$(curl -s -o /dev/null -w "%{http_code}" -X POST "$BASE/plugins/install" "${H[@]}" -d '{"manifest":{"name":"evil","version":"1.0.0","api_version":"1","ports":[{"name":"x","type":"image"}],"code":"alert(1)"}}')
[ "$EVIL" = 422 ] || { echo "FAIL: plugin code not rejected ($EVIL)"; exit 1; }
echo "plugin code rejected ok"
echo "DEMO_OK"
