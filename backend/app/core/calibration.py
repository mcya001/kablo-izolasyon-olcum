"""CS-6T kartı ile piksel/mm kalibrasyonu.

Akış: gri ton -> Gauss bulanıklaştırma -> Otsu ters eşik -> morfolojik kapama ->
dış konturlar -> alan ve dairesellik filtresi -> aykırı nokta ayıklamalı çember
uydurma -> çap sırasına göre eşleştirme -> iki kalibrasyon yöntemi ve hata metrikleri.
"""
import argparse
import json
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

from .geometry import fit_circle_robust

CS6T_DIAMETERS_MM = (12.70, 9.53, 6.35)
METHODS = ("mean_ratio", "linear_regression")

MIN_AREA_FRACTION = 0.001  # görüntü alanının %0.1'inden küçük lekeler ve alt sıradaki noktalar elenir
MIN_CIRCULARITY = 0.80  # 4πA/P²; harfler, yazılar ve çizikler bunun çok altında kalır
MAX_FIT_RMS_RATIO = 0.01  # çember uydurma artığı / yarıçap; gerçek daire değilse elenir
RATIO_TOLERANCE = 0.03  # D_i / D_en_büyük oranının bilinen orandan izin verilen bağıl sapması
EDGE_OFFSET_PX = 0.5  # kontur sınır piksellerinin merkezinden geçer, gerçek kenar yarım piksel dışarıdadır
BORDER_MARGIN_PX = 2  # görüntü kenarına bu kadar yakın kontur noktaları çember uydurmaya girmez


class CalibrationError(ValueError):
    """Kalibrasyon yapılamadığında (ör. 3 daire bulunamadı) fırlatılır."""


@dataclass
class Circle:
    """Tespit edilen bir daire (piksel cinsinden)."""

    cx: float
    cy: float
    diameter_px: float
    circularity: float
    fit_rms_px: float
    cut_by_border: bool  # daire kadraj dışına taşıyorsa True; çap görünen yaydan bulunur


def segment_dark_regions(image: np.ndarray) -> np.ndarray:
    """Koyu bölgeleri (siyah daireler) beyaz ön plan olarak döndürür.

    Otsu eşiği aydınlatma ve ton farkına kendiliğinden uyar. Kapama işlemi,
    daire kenarını kesen ince açık çizikleri doldurur; dışbükey kenarı kaydırmaz.
    """
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    _, mask = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    return cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)


def detect_circles(image: np.ndarray) -> list[Circle]:
    """Görüntüdeki daireleri bulur, çapa göre büyükten küçüğe sıralı döndürür.

    RETR_EXTERNAL yalnızca dış konturu verir: dairelerin içindeki beyaz yazılar
    delik olarak kalır ve çapı bozmaz. Kadraja sığmayan dairede kenar üzerindeki
    düz kesim noktaları atılır, çember görünen yaya uydurulur.
    """
    mask = segment_dark_regions(image)
    h, w = mask.shape
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    circles = []
    for contour in contours:
        area = cv2.contourArea(contour)
        if area < MIN_AREA_FRACTION * h * w:
            continue
        circularity = 4 * np.pi * area / cv2.arcLength(contour, True) ** 2
        if circularity < MIN_CIRCULARITY:
            continue
        pts = contour.reshape(-1, 2)
        m = BORDER_MARGIN_PX
        inside = (pts[:, 0] > m) & (pts[:, 0] < w - 1 - m) & (pts[:, 1] > m) & (pts[:, 1] < h - 1 - m)
        cx, cy, r, rms = fit_circle_robust(pts[inside])
        if rms > MAX_FIT_RMS_RATIO * r:
            continue
        circles.append(Circle(cx, cy, 2 * (r + EDGE_OFFSET_PX), circularity, rms, not inside.all()))
    return sorted(circles, key=lambda c: c.diameter_px, reverse=True)


def match_circles(circles: list[Circle], known_mm) -> list[tuple[float, Circle]]:
    """En büyük daireleri bilinen çaplarla piksel çapı sırasına göre eşler.

    Konuma göre değil boyuta göre eşleştirme, döndürülmüş karta dayanıklıdır.
    Oran kontrolü (CS-6T için D2/D1 = 0.75, D3/D1 = 0.50) ölçekten bağımsızdır ve
    yanlış dairenin seçilmesini yakalar.
    """
    known = sorted(known_mm, reverse=True)
    if len(circles) < len(known):
        raise CalibrationError(f"{len(known)} daire bekleniyordu, {len(circles)} daire bulundu.")
    chosen = circles[: len(known)]
    for circle, mm in zip(chosen[1:], known[1:]):
        expected = mm / known[0]
        measured = circle.diameter_px / chosen[0].diameter_px
        if abs(measured - expected) > RATIO_TOLERANCE * expected:
            raise CalibrationError(
                f"Daire oranı uyuşmuyor: {mm} mm için beklenen {expected:.3f}, ölçülen {measured:.3f}."
            )
    return list(zip(known, chosen))


def error_metrics(true_mm: np.ndarray, pred_mm: np.ndarray) -> dict:
    """Daire bazında mutlak ve yüzde hata ile MAE, RMSE ve maksimum yüzde hata."""
    abs_err = np.abs(pred_mm - true_mm)
    pct = 100 * abs_err / true_mm
    return {
        "mae_mm": abs_err.mean(),
        "rmse_mm": np.sqrt(np.mean(abs_err**2)),
        "max_error_pct": pct.max(),
        "per_circle": [
            {"true_mm": t, "predicted_mm": p, "abs_error_mm": e, "error_pct": q}
            for t, p, e, q in zip(true_mm, pred_mm, abs_err, pct)
        ],
    }


def mean_ratio_method(d_px: np.ndarray, d_mm: np.ndarray) -> dict:
    """Yöntem A: kᵢ = Dᵢ,mm / Dᵢ,px; k̄ ortalama, σₖ örneklem standart sapması (n-1)."""
    k = d_mm / d_px
    k_mean = k.mean()
    return {"mm_per_pixel": k_mean, "std": k.std(ddof=1), "k_values": k, **error_metrics(d_mm, k_mean * d_px)}


def linear_regression_method(d_px: np.ndarray, d_mm: np.ndarray) -> dict:
    """Yöntem B: D_mm = a·D_px + b en küçük kareler; R² ve orijinden geçen k_reg karşılaştırması.

    a = Σ(x - x̄)(y - ȳ) / Σ(x - x̄)², b = ȳ - a·x̄, R² = 1 - SS_res / SS_tot,
    orijinden geçen model için k_reg = Σxy / Σx².
    """
    x, y = d_px, d_mm
    a = np.sum((x - x.mean()) * (y - y.mean())) / np.sum((x - x.mean()) ** 2)
    b = y.mean() - a * x.mean()
    pred = a * x + b
    r_squared = 1 - np.sum((y - pred) ** 2) / np.sum((y - y.mean()) ** 2)
    k_reg = np.sum(x * y) / np.sum(x * x)
    origin = error_metrics(y, k_reg * x)
    return {
        "slope_a": a,
        "intercept_b_mm": b,
        "r_squared": r_squared,
        **error_metrics(y, pred),
        "origin_fit": {"k_reg": k_reg, **{key: origin[key] for key in ("mae_mm", "rmse_mm", "max_error_pct")}},
    }


def clean_json(value):
    """NumPy türlerini JSON'a uygun Python türlerine çevirir, 6 anlamlı basamağa yuvarlar."""
    if isinstance(value, dict):
        return {k: clean_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, np.ndarray)):
        return [clean_json(v) for v in value]
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (float, np.floating)):
        return float(f"{float(value):.6g}")
    return value


def calibrate(
    image: np.ndarray,
    image_name: str,
    known_mm=CS6T_DIAMETERS_MM,
    selected_method: str = "linear_regression",
    target_name: str = "CS-6T",
) -> dict:
    """Daireleri bulur, iki yöntemi de hesaplar ve calibration.json içeriğini döndürür."""
    if selected_method not in METHODS:
        raise CalibrationError(f"Bilinmeyen yöntem: {selected_method}")
    pairs = sorted(match_circles(detect_circles(image), known_mm), key=lambda p: p[0])
    d_mm = np.array([mm for mm, _ in pairs], dtype=np.float64)
    d_px = np.array([c.diameter_px for _, c in pairs])
    h, w = image.shape[:2]
    return clean_json(
        {
            "image_name": image_name,
            "image_size_px": [w, h],
            "target_name": target_name,
            "selected_method": selected_method,
            "circles": [
                {
                    "true_mm": mm,
                    "diameter_px": c.diameter_px,
                    "center_px": [c.cx, c.cy],
                    "circularity": c.circularity,
                    "fit_rms_px": c.fit_rms_px,
                    "cut_by_border": c.cut_by_border,
                }
                for mm, c in pairs
            ],
            "mean_ratio": mean_ratio_method(d_px, d_mm),
            "linear_regression": linear_regression_method(d_px, d_mm),
            "created_at": datetime.now().isoformat(timespec="seconds"),
        }
    )


def save_calibration(calib: dict, path: str | Path) -> None:
    """Kalibrasyon sonucunu UTF-8 JSON olarak yazar."""
    Path(path).write_text(json.dumps(calib, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    """Komut satırı: verilen CS-6T görüntülerini kalibre eder, JSON ve grafikleri yazar."""
    from .image_io import read_image
    from .visualize import save_calibration_plot, save_detection_image

    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="CS-6T görüntülerinden piksel/mm kalibrasyonu")
    parser.add_argument("images", nargs="+")
    parser.add_argument("--method", choices=METHODS, default="linear_regression")
    parser.add_argument("--out", default="../outputs/calibration")
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for path in map(Path, args.images):
        image = read_image(path)
        calib = calibrate(image, path.name, selected_method=args.method)
        save_calibration(calib, out / f"{path.stem}_calibration.json")
        save_calibration_plot(calib, out / f"{path.stem}_calibration_plot.png")
        save_detection_image(image, calib, out / f"{path.stem}_detection.png")
        mr, lr = calib["mean_ratio"], calib["linear_regression"]
        print(
            f"{path.name}: D_px={[c['diameter_px'] for c in calib['circles']]} "
            f"kesik={[c['cut_by_border'] for c in calib['circles']]}\n"
            f"  ortalama oran: k={mr['mm_per_pixel']} σ={mr['std']} MAE={mr['mae_mm']} RMSE={mr['rmse_mm']} maks%={mr['max_error_pct']}\n"
            f"  regresyon:     a={lr['slope_a']} b={lr['intercept_b_mm']} R²={lr['r_squared']} MAE={lr['mae_mm']} "
            f"RMSE={lr['rmse_mm']} maks%={lr['max_error_pct']} k_reg={lr['origin_fit']['k_reg']}"
        )


if __name__ == "__main__":
    main()
