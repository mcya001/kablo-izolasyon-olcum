"""Som telli ölçüm çekirdeğinin sentetik halkayla doğrulanması.

Dış çember O1 merkezli, iletken deliği bilinen (dx, dy) kadar kaydırılmış O2 merkezlidir.
Sahte profil mm/piksel = 1 ve b = 0 verdiği için mm değerleri doğrudan piksel değerleridir:
e = |d|, t_min = R - |d| - r (d yönünde), t_max = R + |d| - r (ters yönde).
"""
import math

import cv2
import numpy as np

from app.core.measurement import measure_cable

SIZE = 800
O1 = (400.0, 400.0)
R_OUT, R_IN = 300.0, 150.0
DX, DY = 12.0, -5.0  # görüntü koordinatı: y aşağı doğru
SHIFT = 4


def _circle(img, center, radius, color):
    s = 1 << SHIFT
    cv2.circle(img, (round(center[0] * s), round(center[1] * s)), round(radius * s), color, -1, cv2.LINE_AA, SHIFT)


def test_eccentric_ring_thickness_and_eccentricity():
    img = np.full((SIZE, SIZE, 3), 230, np.uint8)
    o2 = (O1[0] + DX, O1[1] + DY)
    _circle(img, O1, R_OUT, (20, 20, 20))  # siyah izolasyon üst yüzeyi
    _circle(img, o2, R_IN, (230, 230, 230))  # aydınlık iletken
    profile = {"selected_method": "mean_ratio", "mean_ratio": {"mm_per_pixel": 1.0}, "image_size_px": [SIZE, SIZE]}

    r, _ = measure_cable(img, profile, n_measurements=6, image_name="sentetik.png")

    e = math.hypot(DX, DY)  # 13 px
    assert abs(r["eccentricity_px"] - e) < 1.0
    assert abs(r["eccentricity_mm"] - e) < 1.0
    assert abs(r["min_thickness_mm"] - (R_OUT - e - R_IN)) < 1.0
    assert abs(r["max_thickness_mm"] - (R_OUT + e - R_IN)) < 1.0
    # Çaplarda 2 px tolerans: cv2.circle dolu çizimde kenarı yaklaşık yarım piksel taşırabilir.
    assert abs(r["outer_diameter_px"] - 2 * R_OUT) < 2.0
    assert abs(r["inner_diameter_px"] - 2 * R_IN) < 2.0
    # En ince nokta O2'nin O1'den uzaklaştığı yöndedir; açı ekrandaki gibi saat yönünün tersine pozitif.
    theta = math.degrees(math.atan2(-DY, DX)) % 360  # 22.6°
    assert abs(r["min_thickness_angle_deg"] - theta) < 1.0
    assert len(r["thickness_measurements_mm"]) == 6
