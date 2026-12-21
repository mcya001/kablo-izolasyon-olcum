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

## Yöntemler

### Kalibrasyon (CS-6T)

1. **Ön işleme:** Gri ton, Gauss bulanıklaştırma, Otsu ile ters eşikleme ve morfolojik kapama. Siyah daireler ön plan olur, kenarı kesen ince çizikler kapanır.
2. **Daire tespiti:** Yalnızca dış konturlar (`RETR_EXTERNAL`) alınır; dairelerin içindeki beyaz yazılar delik olarak kalır ve çapı bozmaz. Filtreler: alan (görüntünün en az %0.1'i), dairesellik 4πA/P² ≥ 0.80, çember uydurma artığı / yarıçap ≤ 0.01. Görüntü kenarına 2 px'ten yakın noktalar atılır; kadrajdan taşan daire görünen yayına uydurulur (calibration_2).
3. **Çember uydurma:** Kasa en küçük kareler yöntemi (x² + y² + Dx + Ey + F = 0) ve aykırı noktaları 2.5σ ile ayıklayan üç turlu sağlam sürümü. Kontur piksel merkezlerinden geçtiği için yarıçapa 0.5 px eklenir.
4. **Eşleştirme:** Konuma göre değil, piksel çapının büyüklük sırasına göre yapılır (90° döndürmeye dayanıklı). Oran kontrolü: D₂/D₁ ≈ 0.75 ve D₃/D₁ ≈ 0.50 (%3 tolerans).
5. **Yöntemler:** Ortalama oran kᵢ = Dᵢ,mm / Dᵢ,px, ortalama k̄ ve örneklem standart sapması σₖ. Doğrusal regresyon D_mm = a·D_px + b, R² ve karşılaştırma için orijinden geçen k_reg = Σxy / Σx².
6. **Hata metrikleri:** Daire bazında tahmini çap, mutlak hata ve yüzde hata; MAE, RMSE ve maksimum yüzde hata.

### Som telli kablo ölçümü

1. **Üst yüzey maskesi (iki aşamalı Otsu):** t1 = Otsu(tüm görüntü) aydınlık ile koyuyu ayırır. t2 = Otsu(t1 altındaki pikseller) siyah üst yüzeyi, eğik bakış yüzünden görünen gri iç duvardan ayırır. Kalın gri bölge koyu alanın en az %1'iyse maskeden çıkarılır (cable_1 %3.1, cable_2 %5.3; cable_3'te %0.5 olduğu için tek aşama). Siyah ile aydınlık arasındaki kenarlar kalibrasyondaki gibi t1 orta nokta eşiğinde kalır, böylece kalibrasyonda ölçülen b ölçümde de geçerlidir.
2. **Halka:** `RETR_CCOMP` hiyerarşisiyle en büyük dış kontur (kablo dış sınırı) ve onun en büyük deliği (iletken sınırı).
3. **Merkezler ve çaplar:** İki kontura sağlam çember uydurma ile O1, D_dış ve O2, D_iç. Kenar düzeltmesi: dış yarıçap +0.5 px, delik yarıçapı -0.5 px (OpenCV delik konturunu halkanın koyu pikselleri üzerinden çizer).
4. **Kalınlık profili:** O2'den 0.5° adımla 720 ışın, t(θ) = r_dış(θ) - r_iç(θ). Işınlar iletken merkezinden çıkar, çünkü kalınlık iletken yüzeyine dik ölçülür. Açı kuralı: 0° sağ, saat yönünün tersi pozitif.
5. **t_min ve N ölçüm:** θ_min = argmin t(θ); ölçümler θᵢ = θ_min + i·360/N açılarında alınır (N en az 6). Bu ölçümlerin minimum, maksimum ve ortalaması raporlanır.
6. **Eksen kaçıklığı:** e = √[(O2x - O1x)² + (O2y - O1y)²], piksel ve mm cinsinden.
7. **mm dönüşümü:** m = (k̄ ya da a) · s; s, kalibrasyon ile ölçüm görüntüsü arasındaki çözünürlük çarpanıdır. Regresyonda b kenar polaritesine göre uygulanır:

| Büyüklük | Ortalama oran | Doğrusal regresyon |
|---|---|---|
| Dış çap | m·D | m·D + b |
| İç çap | m·D | m·D - b |
| Kalınlık | m·t | m·t + b |
| Eksen kaçıklığı | m·e | m·e |

## Varsayımlar ve sınırlılıklar

- **Çözünürlük farkı:** Kalibrasyon görüntüleri 2560x2560, `cable_1` ve `cable_2` 2048x2048 pikseldir. Aynı görüş alanı varsayımıyla s = 1.25 kullanılır. Bu, toz lekeleriyle doğrulandı: 16 ve 14 eşleşen lekeden s = 0.80008 ve 0.80000, artık 0.8 px (`backend/scripts/check_resolution_scale.py`). Numune düzleminde büyütmenin değişmediği ayrıca varsayılır.
- **cable_3:** 643x626 ve farklı en-boy oranındadır. Aynı kameranın doğal çözünürlükte kırpılmış görüntüsü varsayıldı (s = 1.0). Bu ölçek kalibrasyonla doğrulanamaz ve çıktıda uyarı verilir. Elde edilen 4.09 / 2.12 mm değerleri 4 mm² som telli kabloyla uyumludur.
- **Sabit çap ofseti b:** Üç kalibrasyon görüntüsünde de b +0.10 ile +0.12 mm arasında çıktı (0.105, 0.123, 0.101), yani koyu daireler yaklaşık 5 px küçük ölçülüyor. Otsu eşiği orta noktanın biraz üstünde olduğu için kaynak eşik değildir; aydınlık arka planın koyu bölgeye taşması (parlama) varsayılır. Bu hipotez bilinen çaplı bir referansla doğrulanmadı. cable_3'ün gri halkasında taşma miktarı farklı olabilir.
- **Yükseklik farkı:** Kalibrasyon kartı ile numune üst yüzeyi aynı düzlemde değildir. Telesentrik olmayan lenste bu küçük bir ölçek farkı doğurur; telesentrik lens ya da kartın numune yüksekliğine konması önerilir.
- **Lens distorsiyonu:** Tek katsayı kullanıldığı için ihmal edildi; satranç tahtası deseniyle kamera kalibrasyonu eklenebilir.
- **Kapsam:** Yalnızca som telli kablo ölçülür. Çok telli kablo (dalgalı iç sınır) ve kalite kontrol eşikleri (GEÇTİ/KALDI) geliştirme önerisi olarak bırakıldı.

## Örnek sonuçlar

Tüm dosyalar `examples/` klasöründedir.

**Kalibrasyon** (calibration_1, aktif yöntem: doğrusal regresyon)

| Yöntem | Katsayı | b (mm) | R² | MAE (mm) | RMSE (mm) | Maks. hata |
|---|---|---|---|---|---|---|
| Ortalama oran | k̄ = 0.022017 mm/px, σₖ = 0.000089 | - | - | 0.0260 | 0.0328 | %0.41 |
| Doğrusal regresyon | a = 0.021755 mm/px | +0.1048 | 0.999996 | 0.0046 | 0.0049 | %0.07 |

Üç kalibrasyon görüntüsü (normal, 90° döndürülmüş, gri ton) k̄'yi yaklaşık %0.2 içinde aynı verir.

![Kalibrasyon grafiği](examples/calibration_plot.png)

**Som telli ölçüm** (N = 6, doğrusal regresyon, değerler mm)

| Görüntü | Dış çap | İç çap | Eksen kaçıklığı | t_min (θ_min) | t_maks | t_ort |
|---|---|---|---|---|---|---|
| cable_1 | 25.598 | 12.694 | 0.023 | 6.293 (184.0°) | 6.518 | 6.420 |
| cable_2 | 24.909 | 15.059 | 0.081 | 4.807 (237.5°) | 5.011 | 4.918 |
| cable_3 (s = 1.0 varsayımı) | 4.090 | 2.116 | 0.039 | 0.923 (259.5°) | 1.047 | 0.996 |

İç tutarlılık: (D_dış - D_iç)/2 ile ortalama kalınlık örtüşür (6.45 / 6.42, 4.93 / 4.92, 0.99 / 1.00 mm). cable_2 ortalama oran yöntemiyle ölçüldüğünde t_ort 4.872 mm çıkar; iki yöntem arasındaki fark yaklaşık 0.05 mm'dir.

![cable_2 açıklamalı görsel](examples/cable_2_annotated.png)
