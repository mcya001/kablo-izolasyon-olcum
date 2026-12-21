"""Kalibrasyon grafiği ve açıklamalı görseller.

OpenCV putText Türkçe karakter çizemediği için görseller Matplotlib ('Agg'
arka ucu, ekran gerektirmez) ile üretilir.
"""
import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import Circle as CirclePatch  # noqa: E402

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
