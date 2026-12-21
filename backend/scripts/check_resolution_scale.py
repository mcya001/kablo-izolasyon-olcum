"""Kalibrasyon (2560 px) ile kablo görüntüleri (2048 px) arasındaki ölçeği toz lekeleriyle doğrular.

Sensör ve optik üzerindeki toz lekeleri iki grupta aynı oransal konumda görünür. Her iki
görüntüde küçük koyu lekelerin merkezleri bulunur; p_kablo = s·p_kal eşlemesi en çok çakışmayı
veren s ile aranır, sonra eşleşen çiftlerle p_kablo = s·p_kal + t en küçük karelerle çözülür.
Beklenen s = 2048 / 2560 = 0.8 (mm/piksel çarpanı 1/s = 1.25).

Not: toz sensörle birlikte sabit kaldığı için bu yöntem piksel eşlemesini doğrular; büyütmenin
(odak, çalışma mesafesi) aynı kaldığı ayrı bir varsayımdır.

Kullanım (backend klasöründe): .venv\\Scripts\\python scripts\\check_resolution_scale.py
"""
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.core.image_io import read_image  # noqa: E402

DATA = Path(__file__).resolve().parents[2] / "data"


def dust_centers(path: Path) -> np.ndarray:
    """Yerel arka plandan belirgin koyu, küçük lekelerin merkezleri."""
    gray = cv2.cvtColor(read_image(path), cv2.COLOR_BGR2GRAY)
    background = cv2.medianBlur(gray, 31)
    spots = np.uint8(gray.astype(int) < background.astype(int) - 25) * 255
    _, _, stats, centroids = cv2.connectedComponentsWithStats(spots)
    area = stats[:, cv2.CC_STAT_AREA]
    keep = (area >= 3) & (area <= 400)
    keep[0] = False  # 0 numaralı bileşen arka plandır
    return centroids[keep]


def fit_scale(src: np.ndarray, dst: np.ndarray, tol: float = 3.0):
    """En çok eşleşmeyi veren s'yi tarar, sonra eşleşen çiftlerle s ve öteleme t'yi çözer."""
    def nearest(s):
        d = np.linalg.norm(src[:, None, :] * s - dst[None, :, :], axis=2)
        return d.min(axis=1), d.argmin(axis=1)

    s0 = max(np.arange(0.70, 0.90, 0.0005), key=lambda s: int(np.sum(nearest(s)[0] < tol)))
    dist, j = nearest(s0)
    i = np.where(dist < tol)[0]
    a = np.zeros((2 * len(i), 3))
    a[0::2, 0], a[0::2, 1] = src[i, 0], 1
    a[1::2, 0], a[1::2, 2] = src[i, 1], 1
    rhs = dst[j[i]].reshape(-1)
    sol, *_ = np.linalg.lstsq(a, rhs, rcond=None)
    rms = float(np.sqrt(np.mean((a @ sol - rhs) ** 2)))
    return sol, len(i), len(src), len(dst), rms


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ref = dust_centers(DATA / "calibration" / "calibration_1.jpeg")
    for name in ("cable_1.jpeg", "cable_2.jpeg"):
        (s, tx, ty), n, n_src, n_dst, rms = fit_scale(ref, dust_centers(DATA / "cable" / name))
        print(f"{name}: s = {s:.5f} (1/s = {1 / s:.4f}), t = ({tx:+.2f}, {ty:+.2f}) px, "
              f"{n} eşleşen leke ({n_src} / {n_dst} aday), artık RMS {rms:.2f} px")
