"""Geometri yardımcıları: kontur noktalarına çember uydurma ve açı hesapları.

Açı kuralı: 0° sağ yön, saat yönünün tersi pozitif (ekranda görüldüğü gibi). Görüntüde
y ekseni aşağı baktığı için açı atan2(-dy, dx) ile hesaplanır.
"""
import numpy as np


def polar_angle_deg(dx, dy):
    """Merkeze göre (dx, dy) farkının açısı, [0, 360) derece."""
    return np.degrees(np.arctan2(-np.asarray(dy), np.asarray(dx))) % 360


def point_at(center, radius, angle_deg):
    """Merkezden verilen açı ve uzaklıktaki noktanın görüntü koordinatı (x, y)."""
    a = np.radians(angle_deg)
    return center[0] + radius * np.cos(a), center[1] - radius * np.sin(a)


def fit_circle(points: np.ndarray) -> tuple[float, float, float]:
    """Noktalara cebirsel en küçük kareler (Kasa) çemberi uydurur.

    x² + y² + D·x + E·y + F = 0 denklemi D, E, F için doğrusal bir sistemdir.
    Merkez (-D/2, -E/2), yarıçap sqrt(cx² + cy² - F) olur. Sayısal kararlılık
    için noktalar önce ağırlık merkezine taşınır. Dönüş: (cx, cy, r) piksel.
    """
    pts = np.asarray(points, dtype=np.float64).reshape(-1, 2)
    mean = pts.mean(axis=0)
    x, y = (pts - mean).T
    a = np.column_stack([x, y, np.ones_like(x)])
    (d, e, f), *_ = np.linalg.lstsq(a, -(x**2 + y**2), rcond=None)
    cx, cy = -d / 2, -e / 2
    r = np.sqrt(cx**2 + cy**2 - f)
    return float(cx + mean[0]), float(cy + mean[1]), float(r)


def fit_circle_robust(points: np.ndarray, n_iter: int = 3, k_sigma: float = 2.5):
    """Aykırı noktaları ayıklayarak çember uydurur.

    Her turda yarıçap artığı |d_i - r| > k·σ olan noktalar (çizik, toz çentiği)
    atılır ve kalanlarla yeniden uydurulur. Dönüş: (cx, cy, r, rms_artik_px).
    """
    pts = np.asarray(points, dtype=np.float64).reshape(-1, 2)
    keep = np.ones(len(pts), dtype=bool)
    for _ in range(n_iter):
        cx, cy, r = fit_circle(pts[keep])
        residual = np.hypot(pts[:, 0] - cx, pts[:, 1] - cy) - r
        # Alt sınır 1 px: σ çok küçükken iyi noktaların atılmasını önler.
        keep = np.abs(residual) <= max(k_sigma * residual[keep].std(), 1.0)
    cx, cy, r = fit_circle(pts[keep])
    rms = float(np.sqrt(np.mean((np.hypot(pts[keep, 0] - cx, pts[keep, 1] - cy) - r) ** 2)))
    return cx, cy, r, rms
