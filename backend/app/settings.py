"""Yollar ve sabitler.

DATA_DIR (örnek görüntüler, salt okunur) ve OUTPUT_DIR (tüm çıktılar ve yüklemeler) ortam
değişkenleriyle değiştirilebilir; Docker bunları kullanır. Varsayılanlar repo kökündeki
data/ ve outputs/ klasörleridir. data/ içine hiçbir şey yazılmaz.
"""
import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.environ.get("DATA_DIR", ROOT_DIR / "data")).resolve()
OUTPUT_DIR = Path(os.environ.get("OUTPUT_DIR", ROOT_DIR / "outputs")).resolve()
UPLOAD_DIR = OUTPUT_DIR / "uploads"
ACTIVE_CALIBRATION = OUTPUT_DIR / "calibration.json"

KINDS = ("calibration", "cable")
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff"}
DEFAULT_KNOWN_DIAMETERS_MM = [12.70, 9.53, 6.35]
