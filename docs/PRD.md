# PRD — OmniStudio

Multimodal generative media workflow + job platform for technical evaluators. Central workflow (<3 min, no paid creds, no GPU): register a demo model → author/validate a typed workflow DAG → submit a generation job → watch progress events → cancel-or-complete → download a signed, expiring asset with provenance → run a pinned benchmark.

Non-goals for the slice: real diffusion models, NVML telemetry, distributed Celery workers, S3-compatible storage. Every unavailable capability is labeled in-product and in docs, never silently emulated.
