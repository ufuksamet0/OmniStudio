# BENCHMARKS — OmniStudio

Provenance: Apple M2/8 GB, macOS 27.2, Python 3.12.14, FastAPI 0.115.0, SQLite-WAL, FFmpeg 9.0.2, no NVML. Raw file: `docs/evidence/bench-omni.json` (`scripts/bench.py`, sequential, 0 rate-limit retries).

## API latency (N=30)

| op | min | p50 | p95 | p99 | max |
|---|---|---|---|---|---|
| POST /workflows/validate | 1.23 ms | **1.33 ms** | 1.59 ms | 7.65 ms | 7.65 ms |
| GET /jobs?limit=10 | 1.19 ms | **1.30 ms** | 1.70 ms | 1.96 ms | 1.96 ms |
| GET /settings | 1.04 ms | **1.19 ms** | 1.36 ms | 1.49 ms | 1.49 ms |

## Generation wall time (submit → terminal, includes 0.5 s poll granularity + subprocess spawn)

| modality | wall | events | note |
|---|---|---|---|
| image 256×256 | 526 ms | 4 | Pillow deterministic |
| audio 0.5 s WAV | 528 ms | 4 | synth deterministic |
| video 8f/8fps MP4 | 532 ms | 10 | real FFmpeg encode |
| model3d glTF | 521 ms | 4 | procedural JSON |

Pinned benchmark (image, seed 11): **510 ms**, 5302 bytes, VRAM reported 2000 MB (declared, no NVML).

## Not measured

Multi-GB outputs, concurrent jobs (sequential bench), GPU execution (no CUDA/MPS workers here), Celery/Redis transport (queued).
