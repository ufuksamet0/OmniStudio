# Ürün durumu

Gerçek diffusion görsel/video adaptörleri, yerel konuşma, doğrulanmış model üretimi glTF, sabit workflow ve kalıcı iş/asset kayıtları.

## Mimari

FastAPI + SQLite, subprocess worker, FFmpeg/Pillow, isteğe bağlı PyTorch/Diffusers, Next.js.

## Kabul senaryosu

Fleet kaydı → model kurulumu → Studio veya Workflow → Queue → Assets imzalı indirme.

## Açık doğrulamalar

Yerel görsel üretimi gerçek çıktı ile doğrulandı. 8 GB makinede büyük video modeli doğrulanmadı; CPU/MPS video için en az 16 GB profil uygulanır. CUDA ayrıca doğrulanmalı.

CI tanımı `.github/workflows/verify.yml` içindedir; tanım eklenmesi başarılı CI çalışması anlamına gelmez.
