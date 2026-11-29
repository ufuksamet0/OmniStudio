# THREAT_MODEL — OmniStudio

| Area | Threat | Control |
|---|---|---|
| Identity | key theft, escalation | hashed reveal-once keys, 4 roles, server-side checks, audit |
| Untrusted prompts | injection into shell/ffmpeg | never shell out with interpolation (argv only), size caps, allowlisted filters |
| Uploads/assets | executables, traversal, zip bombs | extension+MIME allowlist, no exec bit, path jail, size caps, sha256 naming |
| Signed URLs | forever-links | HMAC expiry (default 15 min), single asset scope |
| Workers | runaway process, disk fill | timeouts, output size caps, kill on cancel, tempdir cleanup |
| Scheduler | double-booking VRAM | atomic reservation transaction, release on terminal state |
| Supply chain | dep confusion | pinned requirements |
| DoS | huge payloads, floods | body cap, rate limit, bounded queues |

No compliance claims. Retention: assets per-connector policy; hard delete removes bytes + index rows.
