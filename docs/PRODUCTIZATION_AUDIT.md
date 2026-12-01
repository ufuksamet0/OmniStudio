# 06-OmniStudio — eksik ve doğrulama envanteri

Bu kayıt uygulama sırasında güncellenir. Aşağıdaki metin eşleşmeleri tek başına hata kanıtı değildir; test veya demo profilinde bilinçli kullanılan örnekler de bulunabilir.

## İncelenen ürün eksikleri

- [ ] Gerçek yerel diffusion adaptörü
- [ ] Model kimliği/lisansı/donanım kaydı
- [ ] Gerçek ses ve geçerli 3D dosya üretimi
- [ ] Gerçek video üretimi ve donanım kanıtı
- [ ] Kesintili worker ve model kurulum yönetimi

## Kaynakta incelenecek işaretler

- `scripts/bench.py:5` — `(the script registers model+worker if missing is NOT done — run demo.sh first).`
- `apps/web/app/page.tsx:62` — `<p className="lede">Generate with deterministic demo adapters (real FFmpeg for video). Same seed + prompt → byte-identical asset.</p>`
- `apps/web/app/queue/page.tsx:62` — `<td>{["queued", "running"].includes(j.status) && <button className="btn" onClick={() => cancel(j.id)}>Cancel</button>}</td>`
- `services/api/app/store.py:1` — `"""SQLite store (WAL). Single node; Postgres is the queued advanced profile."""`
- `services/api/app/store.py:33` — `status TEXT NOT NULL DEFAULT 'queued', failure TEXT NOT NULL DEFAULT '',`
- `services/api/app/store.py:79` — `status TEXT NOT NULL DEFAULT 'queued', failure TEXT NOT NULL DEFAULT '',`
- `services/api/app/diffusion.py:1` — `"""Real, optional local inference. No synthetic fallback on model/runtime failure."""`
- `services/api/app/sched.py:22` — `"queued": ("running", "cancelled", "failed"),`
- `services/api/app/sched.py:209` — `{"job_id": job_id, "adapter": os.getenv("MEDIA_BACKEND", "demo"), "at": int(time.time())})`
- `services/api/app/schema2.py:8` — `status TEXT NOT NULL DEFAULT 'queued', failure TEXT NOT NULL DEFAULT '',`
- `services/api/app/ai_client.py:32` — `return os.getenv('AI_MODE', 'demo') == 'provider'`
- `services/api/app/main.py:360` — `"queued", body.priority, body.seed, idempotency_key, int(_t.time()), int(_t.time())))`
- `services/api/app/main.py:362` — `cur = conn.execute("UPDATE jobs SET status='running', worker_id=?, updated_at=? WHERE id=? AND status='queued'",`
- `services/api/app/main.py:366` — `return {"id": jid, "status": "queued"}`
- `services/api/app/main.py:398` — `if j["status"] not in ("queued", "running"):`
- `services/api/app/main.py:546` — `need, lic = 0, "demo"`
- `services/api/app/adapter_run.py:35` — `if os.getenv("MEDIA_BACKEND", "demo") != "demo":`
- `services/api/app/adapter_run.py:36` — `raise ValueError("Unsupported MEDIA_BACKEND; use diffusers or explicit demo mode")`
- `services/api/app/adapter_run.py:71` — `raise ValueError(f"unsupported modality '{modality}' (comfy/diffusers queued)")`
- `services/api/app/adapters.py:1` — `"""Deterministic demo adapters (labeled) + real FFmpeg for video.`
- `services/api/app/adapters.py:5` — `honest steering, not generation. Real diffusion backends are queued.`
- `services/api/app/adapters.py:70` — `"asset": {"version": "2.0", "generator": "omnistudio-demo-adapter"},`
- `services/api/app/adapters.py:77` — `"extras": {"prompt": prompt[:200], "demo": True},`
- `services/api/tests/test_phase3.py:20` — `return c.post("/models", json={"name": "m", "modality": "image", "license": "demo-test",`
- `services/api/tests/test_phase4.py:20` — `return c.post("/models", json={"name": "m", "modality": caps[0], "license": "demo",`
- `services/api/tests/test_slice.py:26` — `return c.post("/models", json={"name": f"{modality}-demo", "modality": modality,`
- `services/api/tests/test_slice.py:27` — `"license": "demo", "vram_mb": vram}, headers=h).json()["id"]`
