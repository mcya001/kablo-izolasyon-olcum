"""Pydantic istek ve yanıt modelleri (docs/API.md sözleşmesi).

Kalibrasyon ve ölçüm yanıtları çekirdeğin ürettiği sözlüklerdir; API yalnızca URL alanlarını
ekler, bu yüzden onlar için ayrı yanıt modeli tanımlanmaz.
"""
from typing import Literal

from pydantic import BaseModel, Field

from .settings import DEFAULT_KNOWN_DIAMETERS_MM

Method = Literal["mean_ratio", "linear_regression"]


class ImageInfo(BaseModel):
    """Görüntü Al ve dosya yükleme yanıtı."""

    image_name: str
    image_url: str
    width: int
    height: int


class CalibrationRunRequest(BaseModel):
    image_name: str
    target_name: str = "CS-6T"
    known_diameters_mm: list[float] = Field(default_factory=lambda: list(DEFAULT_KNOWN_DIAMETERS_MM))
    method: Method = "linear_regression"


class CalibrationSaveRequest(BaseModel):
    method: Method | None = None  # boşsa son çalıştırmadaki yöntem kullanılır


class MeasurementRunRequest(BaseModel):
    image_name: str
    cable_type: str = "som_telli"
    section_id: str = ""
    section_date: str = ""
    n_measurements: int = 6  # en az 6 kuralını çekirdek denetler (Türkçe hata mesajı için)
