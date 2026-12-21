"""FastAPI uygulaması (docs/API.md).

API katmanı yalnızca çekirdeği (app.core) çağırır: calibrate() ve measure_cable() çıktıları
olduğu gibi döndürülür, yalnızca görsel ve dosya URL alanları eklenir. Tüm dosyalar
OUTPUT_DIR altına yazılır; DATA_DIR salt okunurdur.
"""
import json
import re
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .core.calibration import CalibrationError, calibrate, save_calibration
from .core.image_io import read_image
from .core.measurement import MeasurementError, measure_cable, save_measurement, save_measurement_csv
from .core.visualize import save_calibration_plot, save_detection_image, save_measurement_image
from .schemas import CalibrationRunRequest, CalibrationSaveRequest, ImageInfo, MeasurementRunRequest
from .settings import ACTIVE_CALIBRATION, DATA_DIR, IMAGE_EXTENSIONS, KINDS, OUTPUT_DIR, UPLOAD_DIR

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Kablo İzolasyon Ölçüm API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.mount("/files/data", StaticFiles(directory=DATA_DIR), name="data")
app.mount("/files/outputs", StaticFiles(directory=OUTPUT_DIR), name="outputs")

# shortcut: tek operatör varsayımı; son sonuçlar bellekte tutulur ve pyplot iş parçacığı güvenli
# değildir. Çok kullanıcılı kullanımda oturum bazlı durum ve çizim için kilit gerekir.
state = {"calibration": None, "measurement": None, "measurement_stem": None, "capture_index": dict.fromkeys(KINDS, 0)}


def _check_kind(kind: str) -> None:
    if kind not in KINDS:
        raise HTTPException(404, f"Bilinmeyen görüntü türü: {kind} (calibration ya da cable olmalı).")


def _safe_name(text: str, default: str) -> str:
    """Dosya adında yalnızca harf, rakam, nokta, tire ve alt çizgi bırakır."""
    return re.sub(r"[^A-Za-z0-9._-]+", "_", text).strip("._") or default


def _file_url(path: Path) -> str:
    """OUTPUT_DIR ya da DATA_DIR altındaki dosyanın /files adresi."""
    for prefix, base in (("/files/outputs", OUTPUT_DIR), ("/files/data", DATA_DIR)):
        if path.is_relative_to(base):
            return f"{prefix}/{quote(path.relative_to(base).as_posix())}"
    raise ValueError(f"Dosya sunulan klasörlerin dışında: {path}")


def _image_info(path: Path) -> dict:
    h, w = read_image(path).shape[:2]
    return {"image_name": path.name, "image_url": _file_url(path), "width": w, "height": h}


def _find_image(kind: str, name: str) -> Path:
    """Görüntüyü önce data/<kind>/, sonra outputs/uploads/<kind>/ altında arar."""
    name = Path(name).name  # dizin geçişini engeller
    for base in (DATA_DIR / kind, UPLOAD_DIR / kind):
        if (base / name).is_file():
            return base / name
    raise HTTPException(404, f"Görüntü bulunamadı: {name}")


def _active_calibration() -> dict | None:
    if not ACTIVE_CALIBRATION.is_file():
        return None
    return json.loads(ACTIVE_CALIBRATION.read_text(encoding="utf-8"))


@app.get("/api/capture/{kind}", response_model=ImageInfo)
def capture(kind: str):
    """Kamera simülasyonu: her çağrıda klasördeki sıradaki örnek görüntü."""
    _check_kind(kind)
    files = sorted(p for p in (DATA_DIR / kind).iterdir() if p.suffix.lower() in IMAGE_EXTENSIONS)
    if not files:
        raise HTTPException(404, "Örnek görüntü bulunamadı.")
    index = state["capture_index"][kind]
    state["capture_index"][kind] = index + 1
    return _image_info(files[index % len(files)])


@app.post("/api/upload/{kind}", response_model=ImageInfo)
async def upload(kind: str, file: UploadFile = File(...)):
    """Dosya yükleme: outputs/uploads/<kind>/ altına kaydeder."""
    _check_kind(kind)
    name = _safe_name(Path(file.filename or "").name, "yukleme.png")
    if Path(name).suffix.lower() not in IMAGE_EXTENSIONS:
        raise HTTPException(415, "Desteklenmeyen dosya türü (jpg, png, bmp, tif).")
    target = UPLOAD_DIR / kind / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(await file.read())
    try:
        return _image_info(target)
    except ValueError:
        target.unlink(missing_ok=True)
        raise HTTPException(422, "Dosya görüntü olarak okunamadı.") from None


@app.post("/api/calibration/run")
def calibration_run(req: CalibrationRunRequest):
    """3 daireyi bulur, iki yöntemi hesaplar; tespit görseli ve kalibrasyon grafiğini yazar."""
    if len(req.known_diameters_mm) != 3 or min(req.known_diameters_mm) <= 0:
        raise HTTPException(422, "Üç dairenin pozitif bilinen çapları girilmelidir.")
    path = _find_image("calibration", req.image_name)
    image = read_image(path)
    try:
        calib = calibrate(image, path.name, req.known_diameters_mm, req.method, req.target_name)
    except CalibrationError as exc:
        raise HTTPException(422, str(exc)) from None
    overlay, plot = OUTPUT_DIR / "calibration_overlay.png", OUTPUT_DIR / "calibration_plot.png"
    save_detection_image(image, calib, overlay)
    save_calibration_plot(calib, plot)
    state["calibration"] = calib
    return {**calib, "overlay_url": _file_url(overlay), "plot_url": _file_url(plot)}


@app.post("/api/calibration/save")
def calibration_save(req: CalibrationSaveRequest):
    """Son kalibrasyonu seçilen yöntemle aktif profil yapar ve outputs/calibration.json yazar."""
    if state["calibration"] is None:
        raise HTTPException(409, "Önce kalibrasyon yapın (Kalibre Et).")
    calib = {**state["calibration"], "selected_method": req.method or state["calibration"]["selected_method"]}
    save_calibration(calib, ACTIVE_CALIBRATION)
    state["calibration"] = calib
    return {**calib, "json_url": _file_url(ACTIVE_CALIBRATION)}


@app.get("/api/calibration/active")
def calibration_active():
    """Aktif kalibrasyon profili; yoksa 404 ve arayüz uyarı gösterir."""
    calib = _active_calibration()
    if calib is None:
        raise HTTPException(404, "Aktif kalibrasyon yok. Önce kalibrasyon yapın.")
    return calib


@app.post("/api/measurement/run")
def measurement_run(req: MeasurementRunRequest):
    """Aktif kalibrasyonla kesiti ölçer ve açıklamalı görseli yazar."""
    calib = _active_calibration()
    if calib is None:
        raise HTTPException(409, "Aktif kalibrasyon yok. Önce kalibrasyon yapıp ölçüme aktarın.")
    path = _find_image("cable", req.image_name)
    image = read_image(path)
    try:
        result, geometry = measure_cable(image, calib, req.n_measurements, path.name,
                                         req.section_id, req.section_date, req.cable_type)
    except MeasurementError as exc:
        raise HTTPException(422, str(exc)) from None
    stem = _safe_name(req.section_id, path.stem)
    annotated = OUTPUT_DIR / f"{stem}_annotated.png"
    save_measurement_image(image, result, geometry, annotated)
    state["measurement"], state["measurement_stem"] = result, stem
    return {**result, "annotated_url": _file_url(annotated)}


@app.post("/api/measurement/report")
def measurement_report():
    """Son ölçümü measurement.json ve CSV olarak dışa aktarır; açıklamalı görselin adresini verir."""
    if state["measurement"] is None:
        raise HTTPException(409, "Önce ölçüm yapın (Hesapla).")
    stem = state["measurement_stem"]
    json_path, csv_path = OUTPUT_DIR / f"{stem}_measurement.json", OUTPUT_DIR / f"{stem}_measurement.csv"
    save_measurement(state["measurement"], json_path)
    save_measurement_csv(state["measurement"], csv_path)
    return {"json_url": _file_url(json_path), "csv_url": _file_url(csv_path),
            "image_url": _file_url(OUTPUT_DIR / f"{stem}_annotated.png")}
