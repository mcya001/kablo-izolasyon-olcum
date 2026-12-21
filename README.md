# Kablo İzolasyon Kalınlığı Ölçüm Sistemi

Görüntü işleme tabanlı, iki modüllü bir prototip: CS-6T kalibrasyon kartıyla piksel/mm kalibrasyonu ve som telli kablo kesitinde izolasyon kalınlığı, iç ve dış çap ile eksen kaçıklığı ölçümü.

TÜBİTAK 2247-C STAR Stajyer Araştırmacı Burs Programı, 5250080 numaralı proje mülakat görevi kapsamında geliştirilmiştir.

**Teknolojiler:** Python, FastAPI, React (Vite), OpenCV, NumPy, Matplotlib, Docker Compose, Pytest. Model eğitimi yoktur; yalnızca klasik görüntü işleme kullanılır.

## Proje özeti

1. **Kalibrasyon modülü:** CS-6T kartındaki 3 büyük daireyi (12.70, 9.53, 6.35 mm) tespit eder, piksel/mm dönüşümünü iki yöntemle (ortalama oran ve doğrusal regresyon) hesaplar, mutlak ve yüzde hata, MAE, RMSE ve R² değerlerini raporlar. Seçilen yöntem `calibration.json` olarak kaydedilir ve ölçüm modülüne aktarılır.
2. **Som telli kablo ölçüm modülü:** Aktif kalibrasyonla dış sınırı ve dış merkezi O1, iç sınırı ve iç merkezi O2, dış ve iç çapı, en ince noktayı (t_min, θ_min), θ_min'den başlayan N açısal kalınlık ölçümünü (N en az 6) ve eksen kaçıklığını e = |O2 - O1| hesaplar. Açıklamalı görsel, `measurement.json` ve CSV raporu üretir.

Dönüşüm katsayısı hiçbir zaman elle girilmez; ölçüm her zaman kaydedilmiş aktif kalibrasyon profilini kullanır.

## Mimari

Üç katman vardır ve bağımlılık yalnızca yukarıdan aşağıya doğrudur:

| Katman | Konum | Görev |
|---|---|---|
| Çekirdek | `backend/app/core` | Saf görüntü işleme: daire tespiti, çember uydurma, kalibrasyon yöntemleri, halka sınırları, kalınlık profili, grafik ve açıklamalı görsel. FastAPI'ye bağımlı değildir, tek başına test edilir. |
| API | `backend/app/main.py`, `schemas.py`, `settings.py` | FastAPI uç noktaları ve Pydantic modelleri. Yalnızca çekirdeği çağırır, sonucu JSON olarak döndürür, çıktıları `/files` altında sunar. |
| Arayüz | `frontend/src` | React (Vite) operatör arayüzü: Kalibrasyon ve Som Telli Ölçüm sekmeleri. API'ye `fetch` ile bağlanır. |

Ön yüz ile arka uç arasındaki sözleşme: [docs/API.md](docs/API.md)

```
React arayüzü  --/api, /files-->  FastAPI (main.py)  -->  core (OpenCV, NumPy, Matplotlib)
   (Vite proxy ya da nginx)                                     |
                                                     data/ (girdi)  outputs/ (çıktı)
```

## Klasör yapısı

```
kablo-izolasyon-olcum/
├── README.md
├── docker-compose.yml
├── docs/                 GOREV.md (gereksinimler), PLAN.md (aşamalar), API.md (API sözleşmesi)
├── data/
│   ├── calibration/      CS-6T kalibrasyon görüntüleri
│   └── cable/            som telli kablo kesit görüntüleri
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py       FastAPI uygulaması ve uç noktalar
│   │   ├── schemas.py    Pydantic istek ve yanıt modelleri
│   │   ├── settings.py   yollar ve sabitler
│   │   └── core/         saf görüntü işleme katmanı
│   └── tests/            pytest (sentetik görüntüler)
├── frontend/
│   ├── Dockerfile        Node ile derleme + nginx
│   ├── nginx.conf        /api ve /files isteklerini arka uca iletir
│   └── src/              App, CalibrationPanel, MeasurementPanel, ImageSource, api.js
└── outputs/              çalışma zamanı çıktıları (git dışı)
```

## Yerel kurulum ve çalıştırma

Gereksinimler: Python 3.10+ ve Node.js 18+.

**1. Arka uç** (`backend` klasöründe):

```bash
python -m venv .venv
# Windows
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
# Linux / macOS
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app.main:app --reload --port 8000
```

API `http://localhost:8000` adresinde, etkileşimli dokümantasyon `http://localhost:8000/docs` adresinde açılır.

**2. Ön yüz** (`frontend` klasöründe, ayrı bir terminalde):

```bash
npm install
npm run dev
```

Arayüz `http://localhost:5173` adresinde açılır. Vite, `/api` ve `/files` isteklerini 8000 portundaki arka uca yönlendirir.

**3. Testler** (`backend` klasöründe):

```bash
.venv\Scripts\python -m pytest -q        # Windows
.venv/bin/python -m pytest -q            # Linux / macOS
```

**Kullanım akışı:** Kalibrasyon sekmesinde Görüntü Al, Kalibre Et, yöntem seçimi ve Kaydet / Ölçüme Aktar. Ardından Som Telli Ölçüm sekmesinde Görüntü Al, kesit bilgileri, Hesapla ve Rapor Oluştur. Çıktılar `outputs/` klasörüne yazılır.

## Docker ile çalıştırma

Kök klasörde:

```bash
docker compose up --build
```

- Arayüz: `http://localhost:8080` (nginx; `/api` ve `/files` isteklerini `backend` servisine iletir)
- API: `http://localhost:8000`

`data/` klasörü konteynere salt okunur, `outputs/` klasörü yazılabilir birim olarak bağlanır. Arka uç bu yolları `DATA_DIR` ve `OUTPUT_DIR` ortam değişkenlerinden okur.

> **Not:** Docker yapılandırması gözden geçirildi ancak geliştirme makinesinde Docker kurulu olmadığı için çalıştırılarak doğrulanamadı.
