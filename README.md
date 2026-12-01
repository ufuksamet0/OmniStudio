# OmniStudio — yerel medya üretimi

Gerçek diffusion görsel/video adaptörleri, yerel konuşma, doğrulanmış model üretimi glTF, sabit workflow ve kalıcı iş/asset kayıtları.

Ürünleştirme uygulanıyor. Derleme, birim testi ve canlı kanıtlar ayrı izlenir; bu sürüm tüm kabul testleri tamamlanmış bir final release olarak etiketlenmedi.

## Bağımsız kurulum

macOS, Linux veya Windows üzerinde Python 3.12+ ve Linux container çalıştırabilen Docker Desktop/Engine + Compose gerekir. Bu klasör diğer dokuz proje olmadan kullanılabilir.

```sh
python3 scripts/product.py up --build -d
```

Windows PowerShell'de aynı komutu `python` ile çalıştırın. Arayüz: http://localhost:3006. İlk açılışta **Create owner access**, ardından anahtarı **Copy access key for recovery** ile güvenli biçimde saklayın. Anahtar tarayıcı sekmesi oturumunda tutulur.

Sağlayıcı için `AI_PROVIDER_FILE` ortam değişkenini özel dosyanıza ayarlayın. CV paketi içinde üst klasördeki AIprovider.md otomatik okunur. Dosya biçimi `baseurl=...`, `api=...`, `model id=...`; alternatif olarak AI_BASE_URL, AI_API_KEY, AI_MODEL ortam değişkenlerini kullanın. Kimlik bilgilerini repoya eklemeyin. Web'de sağlayıcı yapılandırması yetkili ve gerekli bağlamın dışarı gönderilmesini belirler. Normal testler sağlayıcıya çağrı yapmaz.

Demo için açıkça `AI_MODE=demo` kullanın. OmniStudio medya demosu ayrıca `MEDIA_BACKEND=demo` ister. Ürün profili model hatasında sentetik başarıya dönmez. `.env.example` port ve yerel model ayarlarını açıklar. Python sağlayıcı istemcilerinde `AI_DAILY_REQUEST_LIMIT` varsayılanı 1000 dış istek/UTC gündür; 0 dış çağrıyı kapatır.

## İşletim ve yedek

```sh
python3 scripts/product.py ps
python3 scripts/product.py logs --tail 100
python3 scripts/product.py backup ../06-OmniStudio-backup.tar.gz
python3 scripts/product.py restore ../06-OmniStudio-backup.tar.gz --target ../06-OmniStudio-restored
python3 scripts/product.py stop
python3 scripts/product.py start
```

Yedek komutu tutarlılık için bu ürünün servislerini durdurur, /data ve /work volume içeriğini alır ve önceden çalışan servisleri yeniden başlatır. Model cache'i hariçtir. Kurulum şifreleme/imza anahtarları yedeğe dahildir; arşivi özel saklayın. Restore yalnız boş ayrı dizine çıkarır ve SHA-256 kontrol eder; çalışan volume'u otomatik değiştirmez. `down -v` veriyi siler; rutin durdurmada kullanmayın.

## Mimari

FastAPI + SQLite, subprocess worker, FFmpeg/Pillow, isteğe bağlı PyTorch/Diffusers, Next.js. Her kurulum tek API replika kullanır. Veritabanı, anahtarlar, model ayarları ve volume'lar diğer projelerden bağımsızdır. API ve web host portları varsayılan olarak loopback'e bağlanır.

## Portföy senaryosu

Fleet kaydı → model kurulumu → Studio veya Workflow → Queue → Assets imzalı indirme.

## Doğrulama ve açık sınırlar

Yerel görsel üretimi gerçek çıktı ile doğrulandı. 8 GB makinede büyük video modeli doğrulanmadı; CPU/MPS video için en az 16 GB profil uygulanır. CUDA ayrıca doğrulanmalı. macOS üzerinde yerel kontroller yürütülüyor. Linux/macOS/Windows için eklenen CI iş akışları henüz uzakta çalıştırılmadı; tüm host platformları doğrulanmış sayılmaz. Güncel kanıtlar `docs/evidence/` altında, açık madde envanteri `docs/PRODUCTIZATION_AUDIT.md` dosyasındadır.

Eski faz belgeleri [LEGACY_README](docs/LEGACY_README.md) altında tarihsel kayıt olarak korunur; eski demo/üçüncü taraf entegrasyon iddiaları yeni profilin kanıtı değildir.
