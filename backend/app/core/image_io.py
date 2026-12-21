"""Görüntü okuma yardımcısı."""
from pathlib import Path

import cv2
import numpy as np


def read_image(path: str | Path) -> np.ndarray:
    """Görüntüyü BGR olarak okur.

    cv2.imread Windows'ta Türkçe karakterli yolları (ör. "Dönem") açamadığı için
    dosya önce bayt olarak okunur, sonra cv2.imdecode ile çözülür.
    """
    image = cv2.imdecode(np.fromfile(str(path), dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError(f"Görüntü okunamadı: {path}")
    return image
