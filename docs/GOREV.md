# Görev Gereksinimleri (Özet)

Kaynak: "Kablo İzolasyon Kalınlığının Ölçümü için Görüntü İşleme Tabanlı Sistemin Geliştirilmesi" görev dokümanı ve "EK Kablo Ölçüm Yaklaşımları". Süre yaklaşık 2 saattir. Amaç üretime hazır bir sistem değil; görüntü işleme yaklaşımı, doğruluk bilinci, yazılım mimarisi (React + FastAPI), kod düzeni ve çalışma biçiminin görülmesidir.

## 1. Kalibrasyon modülü (CS-6T)
- Yalnızca net okunan 3 büyük daire kullanılır: 0.500 in = 12.70 mm, 0.375 in = 9.53 mm, 0.250 in = 6.35 mm. Alt sıradaki küçük noktalar alan/boyut filtresiyle elenir.
- Eşleştirme konuma göre değil, piksel çapının büyüklük sırasına göre yapılır (görüntülerden biri 90° döndürülmüş).
- Dairelerin içindeki beyaz yazılar kontur ve çap hesabını bozmamalıdır; kartın sol kenarı kadraj dışında kalabilir.
- Aydınlatma ve ton farkları ile toz/leke gürültüsü vardır; alan ve dairesellik filtreleriyle yalnızca 3 büyük daire seçilir.
- Katsayı yönü: mm_per_pixel (mm/piksel).
- Ortalama oran yöntemi: kᵢ = Dᵢ,mm / Dᵢ,px; ortalama k̄ ve standart sapma σₖ raporlanır.
- Doğrusal regresyon yöntemi: D_mm = a·D_px + b; isteğe bağlı olarak orijinden geçen D_mm = k_reg·D_px ile karşılaştırılır.
- Her iki yöntem için: daire bazında tahmini çap, mutlak hata (mm), yüzde hata, MAE, RMSE; regresyon için R².
- Kullanıcı aktif yöntemi seçer; sonuç calibration.json olarak kaydedilir ve ölçüm modülüne aktarılır. Katsayı elle girilmez.

## 2. Som telli kablo ölçüm modülü
Kapsam yalnızca tek damarlı som telli kablodur; çok telli ve üç damarlı kablolar kapsam dışıdır.
- Kalibrasyon parametreleri aktif ölçek olarak yüklenir.
- Kablo dış sınırı ve dış merkez O1 (kablonun merkezi) bulunur.
- İletken / iç bölge sınırı ve iç merkez O2 (iletkenin merkezi) bulunur.
- Dış ve iç çap piksel ve mm cinsinden hesaplanır.
- İzolasyonun en ince olduğu nokta t_min ve açısı θ_min (derece) bulunur.
- t_min noktasından başlayarak N açısal ölçüm alınır (varsayılan ve en az 6; 6 ölçüm için 60°, 10 ölçüm için 36° aralık).
- Bu ölçümlerin minimum, maksimum ve ortalaması (mm) raporlanır.
- Eksen kaçıklığı e = √[(O2x - O1x)² + (O2y - O1y)²], piksel ve mm cinsinden hesaplanır.
- Sonuçlar görsel ve sayısal olarak sunulur.

## 3. Arayüz (React + FastAPI, zorunlu)
Kalibrasyon ekranı
- Girdiler: kalibrasyon görüntüsü, hedef adı (varsayılan CS-6T), 3 dairenin bilinen çapları (12.70, 9.53, 6.35 mm), aktif yöntem (ortalama oran veya doğrusal regresyon).
- Görüntü Al: kamerayı simüle ederek verilen CS-6T görüntülerinden birini yükler (dosya yükleme de desteklenebilir).
- Kalibre Et: 3 daireyi tespit eder; iki yöntemin sonuçlarını ve MAE, RMSE, R², yüzde hata metriklerini tablo ve grafikle gösterir.
- Kalibrasyonu Kaydet / Ölçüme Aktar: aktif parametreleri calibration.json olarak kaydeder ve ölçüm modülüne aktarır.
- Yenile: ekranı sıfırlar.

Som telli ölçüm ekranı
- Girdiler: kablo tipi (Som Telli), kesit görüntüsü, kesit bilgileri (Kesit ID, kesit alınma tarihi vb.), ölçüm sayısı N (varsayılan ve en az 6), aktif kalibrasyon profili (otomatik ya da tek tıkla alınır; kalibrasyon yoksa uyarı gösterilir).
- Görüntü Al: verilen som telli kablo görüntülerinden birini yükler.
- Hesapla: aktif kalibrasyonla ölçer; sonuçları tablo ve açıklamalı görsel olarak gösterir.
- Yenile: ekranı ve form alanlarını sıfırlar.
- Rapor Oluştur: sonuçları JSON ve açıklamalı görsel olarak dışa aktarır (CSV bonus).

## 4. Çıktılar
Değerler temsilidir; teslim edilen dosyalar verilen görüntülerden üretilmelidir. Alanlar korunur, gerekirse ek alan eklenebilir.

calibration.json
```json
{
  "image_name": "cs6t_sample_01.png",
  "selected_method": "linear_regression",
  "circles": [
    { "true_mm": 6.35, "diameter_px": 254.6 },
    { "true_mm": 9.53, "diameter_px": 380.8 },
    { "true_mm": 12.70, "diameter_px": 508.4 }
  ],
  "mean_ratio": { "mm_per_pixel": 0.024983, "std": 0.000043, "mae_mm": 0.0094, "rmse_mm": 0.0114, "max_error_pct": 0.17 },
  "linear_regression": { "slope_a": 0.025019, "intercept_b_mm": -0.0124, "r_squared": 0.999983, "mae_mm": 0.01, "rmse_mm": 0.0106, "max_error_pct": 0.16 }
}
```

measurement.json
```json
{
  "section_id": "SOM-2026-014",
  "section_date": "2026-12-20",
  "cable_type": "som_telli",
  "image_name": "som_telli_1.jpg",
  "calibration": { "method": "mean_ratio", "mm_per_pixel": 0.024983 },
  "outer_center_px": [512.4, 488.2],
  "inner_center_px": [506.1, 482.5],
  "outer_diameter_mm": 8.56,
  "inner_diameter_mm": 4.96,
  "eccentricity_mm": 0.212,
  "min_thickness_angle_deg": 135.0,
  "thickness_measurements_mm": [1.59, 1.70, 1.91, 2.01, 1.89, 1.70],
  "min_thickness_mm": 1.59,
  "max_thickness_mm": 2.01,
  "mean_thickness_mm": 1.80
}
```

Açıklamalı görselde: dış sınır, iç sınır, dış merkez, iç merkez, ölçüm çizgileri, minimum kalınlık noktası ve hesaplanan temel değerler.

## 5. Teknoloji
Zorunlu: Python 3.10+, FastAPI (Uvicorn, Pydantic), React (Vite), OpenCV, NumPy, Git ve GitHub. Önerilen: Matplotlib, Recharts veya Chart.js; Axios veya Fetch. Bonus: Docker ve Docker Compose, Pytest. Derin öğrenme modeli eğitilmez.

## 6. GitHub, Docker ve teslim
- Tek büyük commit yerine süreci gösteren anlamlı commit'ler.
- Docker bonustur; önce çalışan kalibrasyon, ölçüm ve React + FastAPI entegrasyonu gelir. Docker olmasa da README'de yerel çalıştırma komutları açıkça yazılır.
- Teslim: GitHub repo bağlantısı, çalışan uygulama (kalibrasyon -> ölçüm akışı), README (kurulum, çalıştırma, yöntemler, varsayımlar), örnek çıktılar (calibration.json, measurement.json, kalibrasyon grafiği, açıklamalı kablo görseli), kısa demo ve açıklama; bonus olarak Dockerfile / docker-compose.yml, CSV raporu, testler.

## 7. Değerlendirme
Temel işlevler, okunabilir ve düzenli kod, basit ama uygun mimari, anlamlı commit'ler, Docker ile çalıştırılabilirlik, yeterli README, kablo parametrelerinin uygun yöntemlerle hesaplanması.
