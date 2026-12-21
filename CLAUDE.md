# CLAUDE.md

Bu dosya, bu repoda çalışan yapay zeka asistanı (Claude) için kalıcı talimatlardır ve her oturumun başında okunur. Görev gereksinimlerinin özeti `docs/GOREV.md`, aşama planı ve güncel durum `docs/PLAN.md` dosyasındadır.

## Proje özeti

TÜBİTAK 2247-C STAR Stajyer Araştırmacı Burs Programı, 5250080 numaralı "Kablo İzolasyonu İçin Optik ve Görüntü İşleme Tabanlı Yüksek Hassasiyetli Ölçüm ve Değerlendirme Cihazının Geliştirilmesi" projesinin mülakat görevi. İki modüllü bir prototip:

1. **Kalibrasyon modülü:** CS-6T kartındaki 3 büyük daireden (12.70, 9.53, 6.35 mm) piksel/mm dönüşümünü iki yöntemle hesaplar (ortalama oran, doğrusal regresyon), hata metriklerini (mutlak ve yüzde hata, MAE, RMSE, R²) raporlar, `calibration.json` ve kalibrasyon grafiği üretir.
2. **Som telli kablo ölçüm modülü:** Aktif kalibrasyonla dış sınır ve merkez O1, iç sınır ve merkez O2, dış ve iç çap, en ince nokta t_min ve açısı θ_min, θ_min'den başlayan N açısal ölçüm (N en az 6), min/maks/ortalama kalınlık ve eksen kaçıklığı e = |O2 - O1| hesaplar; açıklamalı görsel ve `measurement.json` üretir.

Mimari zorunludur: FastAPI arka uç + React (Vite) ön yüz.

## Değişmez kurallar

- Teknolojiler: Python 3.10+, FastAPI (Uvicorn, Pydantic), React (Vite), OpenCV, NumPy, Matplotlib. Bonus: Docker Compose, Pytest. Model eğitimi yapılmaz, yalnızca klasik görüntü işleme kullanılır.
- Kapsam: yalnızca tek damarlı som telli kablo. Ölçülecek görüntüler `data/cable` altındaki `cable_1.jpeg`, `cable_2.jpeg` ve `cable_3.jpg` dosyalarıdır. EK dokümandaki iç kenarı pürüzlü çok telli kablo kesiti (Şekil 2 a ve b) kapsam dışıdır.
- Dil: commit mesajları, arayüz metinleri, README, yorumlar ve docstring'ler Türkçe. Kod tanımlayıcıları (sınıf, fonksiyon, değişken) İngilizce ve ASCII. JSON anahtarları görev dokümanındaki şemayla birebir aynıdır.
- Yazım: metinlerde em-dash ve ünlem işareti kullanılmaz.
- Dönüşüm katsayısı asla elle girilmez; ölçüm modülü her zaman aktif kalibrasyon profilini kullanır.
- `backend/app/core` saf görüntü işleme katmanıdır ve FastAPI'ye bağımlı değildir. API katmanı yalnızca çekirdeği çağırır ve sonucu döndürür. Böylece çekirdek tek başına test edilebilir.

## Çalışma biçimi

- Her seferinde yalnızca bir aşama yapılır; proje tek seferde yazılmaz.
- Aşama sonunda kod gerçek görüntülerle çalıştırılır ve sonuç doğrulanır.
- Kullanıcıya ne yapıldığı, hangi sınıf ve fonksiyonun ne iş yaptığı ve neden öyle yapıldığı kısaca anlatılır. Kullanıcı projeyi yüz yüze görüşmede savunacaktır.
- `docs/PLAN.md` içindeki durum güncellenir, ardından Türkçe mesajla commit atılır ve push edilir. Sonra durulur ve kullanıcının "devam" demesi beklenir.
- Plan hazırdır; kapsam yeniden tartışılmaz, doğrudan uygulanır. Süreyi uzatan ağır süreç skill'leri kullanılmaz. Aşama 4'te arayüz için yüklü tasarım skill'leri (ör. impeccable) kullanılır.
- Commit mesajı biçimi: kısa, Türkçe, edilgen geçmiş zaman. Örnek: `Kalibrasyon modülü eklendi`.

## Hedef klasör yapısı

```
kablo-izolasyon-olcum/
├── CLAUDE.md
├── README.md
├── docker-compose.yml            (Aşama 5)
├── docs/                         GOREV.md (gereksinimler), PLAN.md (aşamalar)
├── data/
│   ├── calibration/              CS-6T görüntüleri (2560x2560)
│   └── cable/                    som telli kesit görüntüleri
├── backend/
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py               FastAPI uygulaması ve uç noktalar
│   │   ├── schemas.py            Pydantic istek ve yanıt modelleri
│   │   ├── settings.py           yollar ve sabitler
│   │   └── core/
│   │       ├── image_io.py       Türkçe karakterli yollarda görüntü okuma
│       ├── geometry.py       çember uydurma, açı yardımcıları
│   │       ├── calibration.py    daire tespiti ve iki kalibrasyon yöntemi
│   │       ├── measurement.py    halka sınırları, O1/O2, kalınlık profili
│   │       └── visualize.py      kalibrasyon grafiği ve açıklamalı görsel
│   └── tests/                    pytest (sentetik görüntüler)
├── frontend/                     React + Vite operatör arayüzü
└── outputs/                      çalışma zamanı çıktıları (git dışı)
```

## Komutlar

```
# Arka uç (backend klasöründe)
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt      (Windows)
.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000

# Ön yüz (frontend klasöründe)
npm install
npm run dev                                                    (http://localhost:5173)

# Testler (backend klasöründe)
.venv\Scripts\python -m pytest -q

# Docker (kök klasörde)
docker compose up --build
```

## Teknik notlar ve varsayımlar

- Kalibrasyon görüntüleri 2560x2560, `cable_1.jpeg` ve `cable_2.jpeg` 2048x2048 pikseldir. Arka plandaki toz lekeleri iki grupta aynı oransal konumda göründüğü için aynı kamera ve görüş alanı varsayılır; ölçümde mm/piksel değeri çözünürlük oranıyla (2560/2048 = 1.25) ölçeklenir ve çıktıda belirtilir.
- `cable_3.jpg` (643x626) farklı en-boy oranında; aynı kameranın doğal çözünürlükte kırpılmış görüntüsü varsayılır (ölçek 1.0) ve `scale_note` ile bildirilir. Bu varsayımla dış çap 4.09 mm, iç çap 2.12 mm çıkar; 4 mm² som telli kabloyla uyumludur.
- Regresyon modelinde (D_mm = a·D_px + b) b, aydınlık arka planın koyu bölgeye taşmasını temsil eder (koyu bölgeler her kenarda yaklaşık 2.4 px küçük görünür; eşik orta noktada olduğu için eşikten gelmez). Kablo görüntüleri aynı ışıkla çekildiği için: dış çap = a·D + b, iç çap (aydınlık delik) = a·D - b, kalınlık = a·t + b, eksen kaçıklığı = a·e (merkezler simetrik kaydığı için b yok). a çözünürlük oranıyla ölçeklenir, b mm cinsinden olduğu için değişmez. Ortalama oranda tüm uzunluklar k̄ ile çevrilir.
- Kenar düzeltmesi: kontur sınır piksellerinin merkezinden geçer. Koyu bölgenin dış konturunda yarıçap +0.5 px; OpenCV delik konturunu çevreleyen koyu piksellerden çizdiği için delik yarıçapı -0.5 px.
- cable_1 ve cable_2 için 1.25 ölçeği toz lekeleriyle doğrulandı (`backend/scripts/check_resolution_scale.py`).
- Kalınlık profili iletken merkezi O2'den çıkan ışınlarla ölçülür. Açı kuralı: 0° sağ yön, saat yönünün tersi pozitif (ekranda görüldüğü gibi).
- OpenCV `putText` Türkçe karakterleri çizemediği için açıklamalı görseller Matplotlib ile ('Agg' arka ucu) üretilir.
- `cable_1.jpeg` iç kenarında yerel çentik ve çıkıntılar var. Bunlar gerçek geometri sayılır: merkez ve çap çember uydurmayla, t_min ise ışın profilinden bulunur.
- Kamera tam dik olmadığından halkanın iç duvarı gri bir hilal olarak görünür. Eşik, siyah üst yüzeyi bu gri bölgeden ayıracak biçimde seçilmelidir: iki aşamalı Otsu, kalın gri bölge koyu alanın en az %1'iyse onu maskeden çıkarır; cable_3'te (gri halka) devreye girmez.
