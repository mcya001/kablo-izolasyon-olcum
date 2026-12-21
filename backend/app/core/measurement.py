"""Som telli kablo kesitinde izolasyon kalınlığı ve eksen kaçıklığı ölçümü.

Akış: aktif kalibrasyon -> iki aşamalı Otsu ile siyah üst yüzey maskesi -> morfolojik
temizlik -> RETR_CCOMP ile dış sınır ve en büyük delik -> çember uydurma (O1, O2) ->
O2'den 0.5° aralıklı ışınlarla kalınlık profili -> t_min ve θ_min -> θ_min'den başlayan
N açısal ölçüm -> mm dönüşümü.

mm dönüşümü (m = mm/piksel x çözünürlük oranı; b = regresyon kesişimi, ortalama oranda 0):
dış çap = m·D + b, iç çap (aydınlık delik) = m·D - b, kalınlık = m·t + b, kaçıklık = m·e.
b, aydınlık arka planın koyu bölgeye taşmasını temsil eder: koyu bölge her kenarda yaklaşık
b/2 küçük görünür. İki merkez de simetrik kaydığı için kaçıklıkta b yoktur.
"""
import argparse
import csv
import json
import sys
from datetime import date, datetime
from pathlib import Path

import cv2
import numpy as np

from .calibration import EDGE_OFFSET_PX, METHODS, clean_json
from .geometry import fit_circle_robust, polar_angle_deg

MIN_MEASUREMENTS = 6
PROFILE_STEP_DEG = 0.5
DARK_MAJORITY = 0.5  # koyu piksellerin bu oranından fazlası daha koyu alt sınıfta olmalı
MIN_THICK_GRAY = 0.01  # kalın gri bölge koyu alanın en az %1'i olmalı (cable_1 %3.2, cable_2 %5.3, cable_3 %0.5)


class MeasurementError(ValueError):
    """Ölçüm yapılamadığında (kablo ya da iç sınır bulunamadı, N < 6) fırlatılır."""


def _kernel(shape) -> np.ndarray:
    """Görüntü boyutuna göre tek sayılı elips çekirdek (2048 px için 5, 643 px için 3)."""
    k = max(3, int(round(min(shape[:2]) / 400)) | 1)
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))


def top_surface_mask(gray: np.ndarray) -> tuple[np.ndarray, dict]:
    """Siyah üst yüzeyi (izolasyonun kesit yüzü) beyaz ön plan olarak döndürür.

    1. Otsu (t1) tüm görüntüde aydınlık arka planı koyu bölgeden ayırır.
    2. Otsu (t2) yalnızca t1'in altındaki piksellerde tekrarlanır. t2 ile t1 arasındaki
       pikseller açma işleminden geçirilir: kenarlardaki ince geçiş şeridi silinir, yalnızca
       kalın gri bölgeler (eğik bakış yüzünden görünen iç duvar hilali ve dış yan duvar) kalır.
    3. Koyu piksellerin çoğu daha koyu alt sınıftaysa (siyah üst yüzey baskın) ve kalın gri
       bölge koyu alanın en az %1'iyse bu bölgeler maskeden çıkarılır. Siyah-beyaz kenarlar
       kalibrasyondaki gibi orta nokta eşiğinde (t1) kalır, böylece b düzeltmesi geçerli olur.
    cable_3'te halka tek bir gri sınıftır, kalın gri bölge yoktur ve ikinci aşama devreye girmez.
    """
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    t1, _ = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    dark = blur[blur <= t1]
    t2, _ = cv2.threshold(dark.reshape(-1, 1), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    kernel = _kernel(gray.shape)
    gray_band = np.uint8((blur > t2) & (blur <= t1)) * 255
    thick_gray = cv2.morphologyEx(gray_band, cv2.MORPH_OPEN, kernel) > 0
    darker_fraction = float(np.mean(dark <= t2))
    thick_gray_fraction = float(np.count_nonzero(thick_gray) / dark.size)
    two_stage = darker_fraction > DARK_MAJORITY and thick_gray_fraction >= MIN_THICK_GRAY
    mask = np.uint8(blur <= t1) * 255
    if two_stage:
        mask[thick_gray] = 0
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)  # yüzeydeki ince açık çizikleri doldurur
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)  # toz ve ince koyu lifleri siler
    info = {"otsu_t1": t1, "otsu_t2": t2, "darker_fraction": darker_fraction,
            "thick_gray_fraction": thick_gray_fraction, "two_stage": two_stage}
    return mask, info


def find_ring(mask: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """En büyük dış konturu (kablo dış sınırı) ve onun en büyük deliğini (iletken sınırı) bulur."""
    contours, hierarchy = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    if not contours:
        raise MeasurementError("Görüntüde kablo kesiti bulunamadı.")
    hierarchy = hierarchy[0]
    outer = max((i for i, h in enumerate(hierarchy) if h[3] == -1), key=lambda i: cv2.contourArea(contours[i]))
    holes = [i for i, h in enumerate(hierarchy) if h[3] == outer]
    if not holes:
        raise MeasurementError("İç sınır (iletken bölgesi) bulunamadı.")
    inner = max(holes, key=lambda i: cv2.contourArea(contours[i]))
    return contours[outer].reshape(-1, 2), contours[inner].reshape(-1, 2)


def resolution_scale(image_shape, calib: dict) -> tuple[float, str | None]:
    """Kalibrasyon ile ölçüm görüntüsü arasındaki mm/piksel çarpanı ve açıklaması.

    Aynı en-boy oranı: aynı kamera ve görüş alanı, farklı çözünürlük varsayılır; çarpan
    W_kal / W_ölçüm (2560/2048 = 1.25, cable_1 ve cable_2'de toz lekeleriyle doğrulandı).
    Farklı en-boy oranı: aynı kameranın doğal çözünürlükte kırpılmış görüntüsü varsayılır
    (çarpan 1.0); bu varsayım kalibrasyonla doğrulanamaz.
    """
    h, w = image_shape[:2]
    w_cal, h_cal = calib["image_size_px"]
    if (w, h) == (w_cal, h_cal):
        return 1.0, None
    if abs(w / h - w_cal / h_cal) < 0.01:
        s = w_cal / w
        return s, (f"Görüntü {w}x{h}, kalibrasyon {w_cal}x{h_cal}: aynı görüş alanı varsayımıyla "
                   f"mm/piksel {s:g} ile ölçeklendi.")
    return 1.0, (f"Görüntü {w}x{h}, kalibrasyondan ({w_cal}x{h_cal}) farklı en-boy oranında: aynı kameranın "
                 "doğal çözünürlükte kırpılmış görüntüsü varsayıldı (ölçek 1.0). Bu ölçek kalibrasyonla doğrulanamaz.")


def active_scale(calib: dict, image_shape) -> dict:
    """Aktif kalibrasyon profilinden bu görüntü için m (mm/piksel) ve b (mm)."""
    method = calib.get("selected_method")
    if method not in METHODS:
        raise MeasurementError(f"Kalibrasyon profilinde geçerli yöntem yok: {method}")
    s, note = resolution_scale(image_shape, calib)
    if method == "mean_ratio":
        k, b = calib["mean_ratio"]["mm_per_pixel"], 0.0
    else:
        k, b = calib["linear_regression"]["slope_a"], calib["linear_regression"]["intercept_b_mm"]
    return {
        "method": method,
        "mm_per_pixel": k * s,
        "intercept_b_mm": b,
        "resolution_scale": s,
        "scale_note": note,
        "calibration_image": calib.get("image_name"),
    }


def radial_profile(points: np.ndarray, center, angles_deg) -> np.ndarray:
    """Konturun, center'dan verilen açılarda çıkan ışınlarla kesişim uzaklığı (px).

    Kontur noktaları açıya göre sıralanıp periyodik doğrusal ara değerleme yapılır.
    """
    dx, dy = points[:, 0] - center[0], points[:, 1] - center[1]
    return np.interp(angles_deg, polar_angle_deg(dx, dy), np.hypot(dx, dy), period=360)


def measure_cable(
    image: np.ndarray,
    calib: dict,
    n_measurements: int = MIN_MEASUREMENTS,
    image_name: str = "",
    section_id: str = "",
    section_date: str = "",
    cable_type: str = "som_telli",
) -> tuple[dict, dict]:
    """Kesiti ölçer. Dönüş: (measurement.json içeriği, çizim için geometri)."""
    if n_measurements < MIN_MEASUREMENTS:
        raise MeasurementError(f"Ölçüm sayısı N en az {MIN_MEASUREMENTS} olmalı.")
    gray = image if image.ndim == 2 else cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    mask, threshold = top_surface_mask(gray)
    outer_pts, inner_pts = find_ring(mask)
    o1x, o1y, r_out, _ = fit_circle_robust(outer_pts)
    o2x, o2y, r_in, _ = fit_circle_robust(inner_pts)
    # Dış kontur koyu sınır piksellerinin merkezinden geçer, gerçek kenar 0.5 px dışarıdadır.
    # OpenCV delik konturunu da halkanın koyu sınır piksellerinden çizer: gerçek kenar 0.5 px
    # deliğin içinde kalır, bu yüzden delik yarıçapı 0.5 px küçülür.
    r_out += EDGE_OFFSET_PX
    r_in -= EDGE_OFFSET_PX
    scale = active_scale(calib, image.shape)
    m, b = scale["mm_per_pixel"], scale["intercept_b_mm"]

    def edges_px(angles):
        o2 = (o2x, o2y)
        return (radial_profile(inner_pts, o2, angles) - EDGE_OFFSET_PX,
                radial_profile(outer_pts, o2, angles) + EDGE_OFFSET_PX)

    grid = np.arange(0, 360, PROFILE_STEP_DEG)
    r_i, r_o = edges_px(grid)
    theta_min = float(grid[np.argmin(r_o - r_i)])
    angles = (theta_min + np.arange(n_measurements) * 360 / n_measurements) % 360
    ri_n, ro_n = edges_px(angles)
    t_mm = m * (ro_n - ri_n) + b
    e_px = float(np.hypot(o2x - o1x, o2y - o1y))
    h, w = image.shape[:2]

    result = clean_json({
        "section_id": section_id,
        "section_date": section_date,
        "cable_type": cable_type,
        "image_name": image_name,
        "image_size_px": [w, h],
        "calibration": scale,
        "outer_center_px": [o1x, o1y],
        "inner_center_px": [o2x, o2y],
        "outer_diameter_px": 2 * r_out,
        "inner_diameter_px": 2 * r_in,
        "outer_diameter_mm": m * 2 * r_out + b,
        "inner_diameter_mm": m * 2 * r_in - b,
        "eccentricity_px": e_px,
        "eccentricity_mm": m * e_px,
        "min_thickness_angle_deg": theta_min,
        "n_measurements": n_measurements,
        "measurement_angles_deg": angles,
        "thickness_measurements_mm": t_mm,
        "min_thickness_mm": t_mm.min(),
        "max_thickness_mm": t_mm.max(),
        "mean_thickness_mm": t_mm.mean(),
        "threshold": threshold,
        "warnings": [scale["scale_note"]] if scale["scale_note"] else [],
        "created_at": datetime.now().isoformat(timespec="seconds"),
    })
    geometry = {
        "outer_points": outer_pts,
        "inner_points": inner_pts,
        "outer_circle": (o1x, o1y, r_out),
        "inner_circle": (o2x, o2y, r_in),
        "angles_deg": angles,
        "r_in_px": ri_n,
        "r_out_px": ro_n,
        "profile_deg": grid,
        "profile_mm": m * (r_o - r_i) + b,
    }
    return result, geometry


def save_measurement(result: dict, path) -> None:
    """measurement.json dosyasını UTF-8 olarak yazar."""
    Path(path).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


def save_measurement_csv(result: dict, path) -> None:
    """Özet alanları ve N açısal ölçümü CSV olarak yazar (utf-8-sig: Excel Türkçe karakterleri doğru açar)."""
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(["alan", "deger"])
        for key in ("section_id", "section_date", "cable_type", "image_name", "outer_diameter_mm",
                    "inner_diameter_mm", "eccentricity_mm", "min_thickness_angle_deg", "min_thickness_mm",
                    "max_thickness_mm", "mean_thickness_mm"):
            writer.writerow([key, result[key]])
        writer.writerow(["kalibrasyon_yontemi", result["calibration"]["method"]])
        writer.writerow(["mm_per_pixel", result["calibration"]["mm_per_pixel"]])
        writer.writerow([])
        writer.writerow(["olcum_no", "aci_deg", "kalinlik_mm"])
        for i, (a, t) in enumerate(zip(result["measurement_angles_deg"], result["thickness_measurements_mm"]), 1):
            writer.writerow([i, a, t])


def main() -> None:
    """Komut satırı: kesit görüntülerini verilen kalibrasyonla ölçer, JSON, CSV ve görsel yazar."""
    from .image_io import read_image
    from .visualize import save_measurement_image

    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Som telli kablo kesitinde izolasyon ölçümü")
    parser.add_argument("images", nargs="+")
    parser.add_argument("--calibration", required=True, help="calibration.json yolu")
    parser.add_argument("--method", choices=METHODS, help="kalibrasyondaki seçili yöntemi geçersiz kılar")
    parser.add_argument("-n", type=int, default=MIN_MEASUREMENTS, help="açısal ölçüm sayısı (en az 6)")
    parser.add_argument("--out", default="../outputs/measurement")
    args = parser.parse_args()
    calib = json.loads(Path(args.calibration).read_text(encoding="utf-8"))
    if args.method:
        calib["selected_method"] = args.method
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for path in map(Path, args.images):
        image = read_image(path)
        result, geometry = measure_cable(image, calib, args.n, image_name=path.name,
                                         section_id=path.stem.upper(), section_date=date.today().isoformat())
        stem = f"{path.stem}_{calib['selected_method']}"
        save_measurement(result, out / f"{stem}_measurement.json")
        save_measurement_csv(result, out / f"{stem}_measurement.csv")
        save_measurement_image(image, result, geometry, out / f"{stem}_annotated.png")
        r = result
        print(f"{path.name} [{r['calibration']['method']}, ölçek {r['calibration']['resolution_scale']}, "
              f"eşik {r['threshold']}]\n"
              f"  dış {r['outer_diameter_mm']} mm ({r['outer_diameter_px']} px), iç {r['inner_diameter_mm']} mm "
              f"({r['inner_diameter_px']} px), e {r['eccentricity_mm']} mm ({r['eccentricity_px']} px)\n"
              f"  θ_min {r['min_thickness_angle_deg']}°, t = {r['thickness_measurements_mm']}\n"
              f"  min/maks/ort {r['min_thickness_mm']} / {r['max_thickness_mm']} / {r['mean_thickness_mm']} mm")


if __name__ == "__main__":
    main()
