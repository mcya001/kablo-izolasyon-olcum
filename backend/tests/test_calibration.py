"""Kalibrasyon çekirdeğinin sentetik görüntüyle doğrulanması.

Piksel çapı bilinen üç siyah daire çizilir; gerçek ölçek K_TRUE mm/piksel olduğundan
iki yöntemin de bu değeri bulması beklenir.
"""
import cv2
import numpy as np

from app.core.calibration import CS6T_DIAMETERS_MM, calibrate

K_TRUE = 0.025  # mm/piksel
SHIFT = 4  # cv2.circle alt piksel koordinat çarpanı: 2**4 = 16


def _draw_card(size=(700, 1450)):
    """Beyaz zemin üzerinde CS-6T'nin 3 büyük dairesi, konumları boyut sırasından bağımsız."""
    img = np.full((*size, 3), 235, np.uint8)
    # (merkez_x, gerçek çap mm): küçük solda, büyük ortada, orta boy sağda
    layout = [(200, 6.35), (650, 12.70), (1150, 9.53)]
    for cx, mm in layout:
        r_px = mm / K_TRUE / 2
        cv2.circle(img, (cx << SHIFT, 350 << SHIFT), round(r_px * (1 << SHIFT)), (20, 20, 20), -1, cv2.LINE_AA, SHIFT)
    # Toz lekeleri: alan filtresiyle elenmeli.
    for x, y in [(80, 80), (1400, 650), (900, 40)]:
        cv2.circle(img, (x, y), 4, (30, 30, 30), -1)
    return img, layout


def test_three_circles_matched_by_size_and_scale_recovered():
    img, layout = _draw_card()
    result = calibrate(img, "sentetik.png", selected_method="mean_ratio")

    circles = result["circles"]
    assert len(circles) == 3
    # Eşleştirme boyut sırasına göre: her bilinen çap, beklenen piksel çaplı ve beklenen konumdaki daireye gitmeli.
    expected_x = {mm: cx for cx, mm in layout}
    for c in circles:
        assert abs(c["center_px"][0] - expected_x[c["true_mm"]]) < 1.0
        assert abs(c["diameter_px"] - c["true_mm"] / K_TRUE) < 2.0
    by_size = sorted(circles, key=lambda c: c["diameter_px"], reverse=True)
    assert [c["true_mm"] for c in by_size] == sorted(CS6T_DIAMETERS_MM, reverse=True)

    assert abs(result["mean_ratio"]["mm_per_pixel"] - K_TRUE) / K_TRUE < 0.005
    assert abs(result["linear_regression"]["slope_a"] - K_TRUE) / K_TRUE < 0.005
    assert result["linear_regression"]["r_squared"] > 0.999
