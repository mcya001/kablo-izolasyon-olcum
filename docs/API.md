# API Sözleşmesi

Ön yüz ve arka uç bu sözleşmeye birebir uyar. Örnek değerler temsilidir.

Arka uç FastAPI ile `http://localhost:8000` adresinde çalışır. Ön yüz, Vite proxy üzerinden `/api` ve `/files` isteklerini arka uca iletir. İstek ve yanıt gövdeleri JSON'dur (dosya yükleme hariç). Hata yanıtı: uygun HTTP kodu ve `{"detail": "Türkçe açıklama"}`.

Statik dosyalar:
- `/files/data/...`: örnek görüntüler (`data/` klasörü)
- `/files/outputs/...`: üretilen çıktılar (`outputs/` klasörü)

Arka uç `DATA_DIR` ve `OUTPUT_DIR` ortam değişkenlerini okur (Docker için); varsayılanlar repo kökündeki `data/` ve `outputs/` klasörleridir.

Görüntü adları (`image_name`) önce `data/<kind>/`, sonra `outputs/uploads/<kind>/` altında aranır. `kind`: `calibration` veya `cable`.

Görsel URL'leri sabit dosya adları taşıyabilir; ön yüz bu URL'lere önbellek kırıcı `?t=<zaman>` ekler.

## Görüntü alma

### GET /api/capture/{kind}
Kamera simülasyonu: her çağrıda ilgili klasördeki sıradaki örnek görüntüyü döndürür.

```json
{ "image_name": "calibration_1.jpeg", "image_url": "/files/data/calibration/calibration_1.jpeg", "width": 2560, "height": 2560 }
```

### POST /api/upload/{kind}
`multipart/form-data`, alan adı `file`. Yanıt `capture` ile aynı yapıdadır; `image_url` değeri `/files/outputs/uploads/<kind>/...` olur.

## Kalibrasyon

Yanıtlar çekirdeğin (`app/core`) ürettiği yapıyla aynıdır; API katmanı yalnızca URL alanlarını ekler.

### POST /api/calibration/run
İstek:
```json
{ "image_name": "calibration_1.jpeg", "target_name": "CS-6T", "known_diameters_mm": [12.70, 9.53, 6.35], "method": "mean_ratio" }
```
`method`: `mean_ratio` veya `linear_regression`. İki yöntem her zaman birlikte hesaplanır; `method` yalnızca `selected_method` alanını belirler.

Yanıt (`calibrate()` çıktısı, yani calibration.json içeriği, ve görsel URL'leri; değerler calibration_1.jpeg için gerçek sonuçtur):
```json
{
  "image_name": "calibration_1.jpeg",
  "image_size_px": [2560, 2560],
  "target_name": "CS-6T",
  "selected_method": "mean_ratio",
  "circles": [
    { "true_mm": 6.35, "diameter_px": 287.232, "center_px": [1444.97, 818.251], "circularity": 0.899, "fit_rms_px": 0.267, "cut_by_border": false },
    { "true_mm": 9.53, "diameter_px": 432.927, "center_px": [1006.88, 876.391], "circularity": 0.898, "fit_rms_px": 0.276, "cut_by_border": false },
    { "true_mm": 12.7, "diameter_px": 579.12, "center_px": [349.423, 926.872], "circularity": 0.897, "fit_rms_px": 0.332, "cut_by_border": false }
  ],
  "mean_ratio": {
    "mm_per_pixel": 0.0220168, "std": 8.89e-05, "k_values": [0.0221076, 0.022013, 0.0219298],
    "mae_mm": 0.026, "rmse_mm": 0.0328, "max_error_pct": 0.411,
    "per_circle": [ { "true_mm": 6.35, "predicted_mm": 6.32393, "abs_error_mm": 0.0261, "error_pct": 0.411 } ]
  },
  "linear_regression": {
    "slope_a": 0.0217549, "intercept_b_mm": 0.10477, "r_squared": 0.999996,
    "mae_mm": 0.0046, "rmse_mm": 0.0049, "max_error_pct": 0.073,
    "per_circle": [ { "true_mm": 6.35, "predicted_mm": 6.35348, "abs_error_mm": 0.0035, "error_pct": 0.055 } ],
    "origin_fit": { "k_reg": 0.0219798, "mae_mm": 0.0267, "rmse_mm": 0.0282, "max_error_pct": 0.578 }
  },
  "created_at": "2026-12-21T11:34:58",
  "overlay_url": "/files/outputs/calibration_overlay.png",
  "plot_url": "/files/outputs/calibration_plot.png"
}
```
`circles`, `k_values` ve her iki `per_circle` dizisi aynı sırada, küçükten büyüğe 3 eleman içerir (örnekte `per_circle` kısaltıldı). `overlay_url` tespit edilen daireleri, `plot_url` kalibrasyon grafiğini gösterir.

### POST /api/calibration/save
İstek: `{ "method": "linear_regression" }`. Son `run` sonucunu seçilen yöntemle (`selected_method`) aktif profil yapar ve `outputs/calibration.json` dosyasını yazar. Önce `run` yapılmadıysa 409 döner.

Yanıt: kaydedilen calibration.json içeriği ve `"json_url": "/files/outputs/calibration.json"`.

### GET /api/calibration/active
Aktif profil: kaydedilmiş calibration.json içeriği (yapısı `run` yanıtıyla aynı). Ölçümde kullanılan katsayı `selected_method` değerine göre seçilir: `mean_ratio` için `mean_ratio.mm_per_pixel` ve b = 0, `linear_regression` için `linear_regression.slope_a` ve `intercept_b_mm`.

Aktif profil yoksa 404 döner; arayüz "Önce kalibrasyon yapın" uyarısı gösterir.

## Som telli ölçüm

### POST /api/measurement/run
İstek:
```json
{ "image_name": "cable_2.jpeg", "cable_type": "som_telli", "section_id": "SOM-2026-001", "section_date": "2026-12-21", "n_measurements": 6 }
```
`n_measurements` en az 6'dır. Aktif kalibrasyon yoksa 409 döner.

Yanıt (`measure_cable()` çıktısı, yani measurement.json içeriği, ve açıklamalı görsel URL'si; değerler cable_2.jpeg ve calibration_1.jpeg ortalama oran profili için gerçek sonuçtur):
```json
{
  "section_id": "SOM-2026-001",
  "section_date": "2026-12-21",
  "cable_type": "som_telli",
  "image_name": "cable_2.jpeg",
  "image_size_px": [2048, 2048],
  "calibration": {
    "method": "mean_ratio", "mm_per_pixel": 0.027521, "intercept_b_mm": 0.0, "resolution_scale": 1.25,
    "scale_note": "Görüntü 2048x2048, kalibrasyon 2560x2560: aynı görüş alanı varsayımıyla mm/piksel 1.25 ile ölçeklendi.",
    "calibration_image": "calibration_1.jpeg"
  },
  "outer_center_px": [1176.23, 1185.77],
  "inner_center_px": [1174.57, 1188.23],
  "outer_diameter_px": 912.133,
  "inner_diameter_px": 557.63,
  "outer_diameter_mm": 25.1028,
  "inner_diameter_mm": 15.3465,
  "eccentricity_px": 2.96681,
  "eccentricity_mm": 0.0816497,
  "min_thickness_angle_deg": 237.5,
  "n_measurements": 6,
  "measurement_angles_deg": [237.5, 297.5, 357.5, 57.5, 117.5, 177.5],
  "thickness_measurements_mm": [4.75905, 4.84242, 4.93092, 4.91104, 4.96545, 4.82074],
  "min_thickness_mm": 4.75905,
  "max_thickness_mm": 4.96545,
  "mean_thickness_mm": 4.8716,
  "threshold": { "otsu_t1": 132.0, "otsu_t2": 53.0, "darker_fraction": 0.93462, "thick_gray_fraction": 0.0526544, "two_stage": true },
  "warnings": ["Görüntü 2048x2048, kalibrasyon 2560x2560: aynı görüş alanı varsayımıyla mm/piksel 1.25 ile ölçeklendi."],
  "created_at": "2026-12-21T11:38:31",
  "annotated_url": "/files/outputs/SOM-2026-001_annotated.png"
}
```
`calibration.mm_per_pixel`, kablo görüntüsünün çözünürlüğüne göre ölçeklenmiş değerdir (`resolution_scale` ile çarpılmış). `warnings` boş olabilir; doluysa arayüzde uyarı olarak gösterilir.

### POST /api/measurement/report
İstek: `{}`. Son ölçüm sonucunu dışa aktarır. Önce ölçüm yapılmadıysa 409 döner.

```json
{ "json_url": "/files/outputs/SOM-2026-001_measurement.json", "csv_url": "/files/outputs/SOM-2026-001_measurement.csv", "image_url": "/files/outputs/SOM-2026-001_annotated.png" }
```
