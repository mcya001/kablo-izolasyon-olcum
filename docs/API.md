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

### POST /api/calibration/run
İstek:
```json
{ "image_name": "calibration_1.jpeg", "target_label": "CS-6T", "known_diameters_mm": [12.70, 9.53, 6.35], "method": "mean_ratio" }
```
`method`: `mean_ratio` veya `linear_regression`. İki yöntem her zaman birlikte hesaplanır; `method` yalnızca `selected_method` alanını belirler.

Yanıt (calibration.json şeması ve ek alanlar):
```json
{
  "image_name": "calibration_1.jpeg",
  "target_label": "CS-6T",
  "selected_method": "mean_ratio",
  "image_size_px": [2560, 2560],
  "circles": [
    {
      "true_mm": 12.70, "diameter_px": 579.3, "center_px": [362.1, 921.4],
      "k_ratio": 0.021923,
      "mean_ratio_pred_mm": 12.69, "mean_ratio_abs_err_mm": 0.01, "mean_ratio_err_pct": 0.08,
      "regression_pred_mm": 12.70, "regression_abs_err_mm": 0.00, "regression_err_pct": 0.02
    }
  ],
  "mean_ratio": { "mm_per_pixel": 0.021923, "std": 0.00004, "mae_mm": 0.009, "rmse_mm": 0.011, "max_error_pct": 0.17 },
  "linear_regression": { "slope_a": 0.02195, "intercept_b_mm": -0.012, "r_squared": 0.99998, "mae_mm": 0.01, "rmse_mm": 0.011, "max_error_pct": 0.16, "k_origin": 0.02193 },
  "overlay_url": "/files/outputs/calibration_overlay.png",
  "plot_url": "/files/outputs/calibration_plot.png"
}
```
`circles` dizisi 3 eleman içerir ve büyükten küçüğe sıralıdır. `overlay_url` tespit edilen daireleri, `plot_url` kalibrasyon grafiğini gösterir.

### POST /api/calibration/save
İstek: `{ "method": "linear_regression" }`. Son `run` sonucunu seçilen yöntemle aktif profil yapar ve `outputs/calibration.json` dosyasını yazar. Önce `run` yapılmadıysa 409 döner.

Yanıt: kaydedilen calibration.json içeriği ve `"json_url": "/files/outputs/calibration.json"`.

### GET /api/calibration/active
```json
{ "image_name": "calibration_1.jpeg", "target_label": "CS-6T", "method": "mean_ratio", "mm_per_pixel": 0.021923, "slope_a": 0.02195, "intercept_b_mm": -0.012, "image_size_px": [2560, 2560], "saved_at": "2026-12-21T11:20:00" }
```
Aktif profil yoksa 404 döner; arayüz "Önce kalibrasyon yapın" uyarısı gösterir.

## Som telli ölçüm

### POST /api/measurement/run
İstek:
```json
{ "image_name": "cable_2.jpeg", "cable_type": "som_telli", "section_id": "SOM-2026-001", "section_date": "2026-12-21", "n_measurements": 6 }
```
`n_measurements` en az 6'dır. Aktif kalibrasyon yoksa 409 döner.

Yanıt (measurement.json şeması ve ek alanlar):
```json
{
  "section_id": "SOM-2026-001",
  "section_date": "2026-12-21",
  "cable_type": "som_telli",
  "image_name": "cable_2.jpeg",
  "calibration": { "method": "mean_ratio", "mm_per_pixel": 0.027404 },
  "outer_center_px": [1110.2, 1121.8],
  "inner_center_px": [1106.5, 1119.0],
  "outer_diameter_px": 860.4,
  "inner_diameter_px": 520.7,
  "outer_diameter_mm": 23.58,
  "inner_diameter_mm": 14.27,
  "eccentricity_px": 4.6,
  "eccentricity_mm": 0.126,
  "min_thickness_angle_deg": 135.0,
  "measurement_angles_deg": [135.0, 195.0, 255.0, 315.0, 15.0, 75.0],
  "thickness_measurements_mm": [4.52, 4.60, 4.71, 4.75, 4.69, 4.58],
  "min_thickness_mm": 4.52,
  "max_thickness_mm": 4.75,
  "mean_thickness_mm": 4.64,
  "scale_note": "Kablo görüntüsü 2048x2048, kalibrasyon 2560x2560; mm/piksel 1.25 ile ölçeklendi.",
  "quality_check": null,
  "annotated_url": "/files/outputs/SOM-2026-001_annotated.png"
}
```
`calibration.mm_per_pixel`, kablo görüntüsünün çözünürlüğüne göre ölçeklenmiş değerdir. `scale_note` ve `quality_check` boş (`null`) olabilir; doluysa arayüzde gösterilir. `quality_check` yapısı: `{ "passed": true, "reasons": ["..."] }`.

### POST /api/measurement/report
İstek: `{}`. Son ölçüm sonucunu dışa aktarır. Önce ölçüm yapılmadıysa 409 döner.

```json
{ "json_url": "/files/outputs/SOM-2026-001_measurement.json", "csv_url": "/files/outputs/SOM-2026-001_measurement.csv", "image_url": "/files/outputs/SOM-2026-001_annotated.png" }
```
