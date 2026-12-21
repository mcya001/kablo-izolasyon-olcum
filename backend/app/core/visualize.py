"""Kalibrasyon grafiği ve açıklamalı görseller.

OpenCV putText Türkçe karakter çizemediği için görseller Matplotlib ('Agg'
arka ucu, ekran gerektirmez) ile üretilir.
"""
import textwrap

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import Circle as CirclePatch  # noqa: E402

from .geometry import point_at  # noqa: E402

METHOD_LABELS = {"mean_ratio": "Ortalama oran", "linear_regression": "Doğrusal regresyon"}
COLORS = {"mean_ratio": "#1f6feb", "linear_regression": "#d1731a"}


def save_calibration_plot(calib: dict, path) -> None:
    """Sol: ölçülen çap ile gerçek çap ve iki yöntemin doğrusu. Sağ: daire bazında yüzde hata."""
    d_px = np.array([c["diameter_px"] for c in calib["circles"]])
    d_mm = np.array([c["true_mm"] for c in calib["circles"]])
    mr, lr = calib["mean_ratio"], calib["linear_regression"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.8))
    xs = np.linspace(0, d_px.max() * 1.08, 100)
    ax1.plot(xs, mr["mm_per_pixel"] * xs, color=COLORS["mean_ratio"],
             label=f"Ortalama oran: D = {mr['mm_per_pixel']:.6f}·D_px")
    ax1.plot(xs, lr["slope_a"] * xs + lr["intercept_b_mm"], "--", color=COLORS["linear_regression"],
             label=f"Regresyon: D = {lr['slope_a']:.6f}·D_px {lr['intercept_b_mm']:+.4f}  (R² = {lr['r_squared']:.6f})")
    ax1.scatter(d_px, d_mm, color="black", zorder=3, label="Tespit edilen daireler")
    for x, y in zip(d_px, d_mm):
        ax1.annotate(f"{y:.2f} mm\n{x:.1f} px", (x, y), textcoords="offset points", xytext=(-62, 6), fontsize=8)
    ax1.set(xlabel="Ölçülen çap (piksel)", ylabel="Gerçek çap (mm)", title="Kalibrasyon doğrusu")
    ax1.legend(fontsize=8, loc="upper left")
    ax1.grid(alpha=0.3)

    idx = np.arange(len(d_mm))
    width = 0.38
    for offset, key in ((-width / 2, "mean_ratio"), (width / 2, "linear_regression")):
        values = [p["error_pct"] for p in calib[key]["per_circle"]]
        bars = ax2.bar(idx + offset, values, width, color=COLORS[key], label=METHOD_LABELS[key])
        ax2.bar_label(bars, fmt="%.3f", fontsize=8)
    ax2.set_xticks(idx, [f"{v:.2f} mm" for v in d_mm])
    ax2.set(ylabel="Yüzde hata (%)", title=(
        f"Daire bazında hata (ortalama oran / regresyon)\n"
        f"MAE {mr['mae_mm']:.4f} / {lr['mae_mm']:.4f} mm,  RMSE {mr['rmse_mm']:.4f} / {lr['rmse_mm']:.4f} mm"))
    ax2.legend(fontsize=8)
    ax2.grid(axis="y", alpha=0.3)

    fig.suptitle(f"{calib['target_name']} kalibrasyonu: {calib['image_name']}  "
                 f"(aktif yöntem: {METHOD_LABELS[calib['selected_method']]})")
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)


def save_detection_image(image: np.ndarray, calib: dict, path) -> None:
    """Tespit edilen daireleri, merkezlerini ve eşleşen bilinen çapları görüntü üzerine çizer."""
    h, w = image.shape[:2]
    fig, ax = plt.subplots(figsize=(8, 8 * h / w))
    ax.imshow(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
    for c in calib["circles"]:
        (cx, cy), r = c["center_px"], c["diameter_px"] / 2
        ax.add_patch(CirclePatch((cx, cy), r, fill=False, color="#00c853", lw=1.8))
        ax.plot(cx, cy, "+", color="#00c853", ms=12, mew=2)
        note = " (kadraj dışına taşıyor)" if c["cut_by_border"] else ""
        ax.text(cx, cy - r - 30, f"{c['true_mm']:.2f} mm = {c['diameter_px']:.1f} px{note}",
                ha="center", va="bottom", fontsize=9, color="black",
                bbox={"facecolor": "white", "alpha": 0.85, "edgecolor": "#00c853"})
    ax.set_axis_off()
    fig.tight_layout(pad=0)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def save_measurement_image(image: np.ndarray, result: dict, geometry: dict, path) -> None:
    """Açıklamalı kesit görseli: dış sınır mavi, iç sınır kırmızı, O1, O2, N ölçüm çizgisi,
    vurgulu t_min ve sağda değer tablosu."""
    o1x, o1y, r_out = geometry["outer_circle"]
    o2x, o2y, _ = geometry["inner_circle"]
    h, w = image.shape[:2]
    pad = 0.35 * r_out
    fig, (ax, side) = plt.subplots(1, 2, figsize=(13, 8), gridspec_kw={"width_ratios": [3, 1.25]})
    ax.imshow(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
    ax.set_xlim(max(0, o1x - r_out - pad), min(w, o1x + r_out + pad))
    ax.set_ylim(min(h, o1y + r_out + pad), max(0, o1y - r_out - pad))
    for key, color, label in (("outer_points", "#1f6feb", "Dış sınır"), ("inner_points", "#e5383b", "İç sınır")):
        pts = np.vstack([geometry[key], geometry[key][:1]])
        ax.plot(pts[:, 0], pts[:, 1], color=color, lw=1.3, label=label)
    ax.plot(o1x, o1y, "+", color="#1f6feb", ms=16, mew=2.5, label="O1 dış merkez")
    ax.plot(o2x, o2y, "x", color="#e5383b", ms=11, mew=2.5, label="O2 iç merkez")

    rows = []
    for i, (a, ri, ro, t) in enumerate(zip(geometry["angles_deg"], geometry["r_in_px"], geometry["r_out_px"],
                                           result["thickness_measurements_mm"])):
        is_min = i == 0  # ölçümler θ_min'den başlar
        color = "#ff8f00" if is_min else "#00c853"
        p_in, p_out = point_at((o2x, o2y), ri, a), point_at((o2x, o2y), ro, a)
        ax.plot([o2x, p_in[0]], [o2y, p_in[1]], ":", color=color, lw=1)
        ax.plot([p_in[0], p_out[0]], [p_in[1], p_out[1]], color=color, lw=4 if is_min else 2.5)
        lx, ly = point_at((o2x, o2y), ro + 0.16 * r_out, a)
        ax.text(lx, ly, f"{t:.3f} mm", ha="center", va="center", fontsize=9, fontweight="bold" if is_min else None,
                bbox={"facecolor": "white", "alpha": 0.85, "edgecolor": color, "boxstyle": "round,pad=0.25"})
        rows.append(f"{i + 1:>2}  {a:6.1f}°  {t:7.3f} mm" + ("  t_min" if is_min else ""))
    ax.legend(loc="lower right", fontsize=8, framealpha=0.9)
    ax.set_title(f"{result['image_name']}   Kesit: {result['section_id'] or '-'}", fontsize=11)
    ax.set_axis_off()

    cal = result["calibration"]
    summary = [
        f"Dış çap        {result['outer_diameter_mm']:.3f} mm",
        f"İç çap         {result['inner_diameter_mm']:.3f} mm",
        f"Eksen kaçıklığı {result['eccentricity_mm']:.3f} mm",
        f"t_min          {result['min_thickness_mm']:.3f} mm",
        f"θ_min          {result['min_thickness_angle_deg']:.1f}°",
        f"t_maks         {result['max_thickness_mm']:.3f} mm",
        f"t_ort          {result['mean_thickness_mm']:.3f} mm",
        "",
        f"Yöntem: {METHOD_LABELS[cal['method']]}",
        f"m = {cal['mm_per_pixel']:.6f} mm/px",
        f"b = {cal['intercept_b_mm']:+.4f} mm",
        f"Çözünürlük oranı: {cal['resolution_scale']:g}",
        "",
        f"N = {result['n_measurements']} ölçüm (θ_min'den {360 / result['n_measurements']:g}° arayla)",
        *rows,
    ]
    if cal["scale_note"]:
        summary += ["", *textwrap.wrap(f"Ölçek notu: {cal['scale_note']}", 38)]
    side.text(0, 1, "\n".join(summary), va="top", ha="left", family="DejaVu Sans Mono", fontsize=9.5)
    side.set_axis_off()
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)
