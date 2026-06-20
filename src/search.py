from __future__ import annotations

import re
from typing import List, Sequence

from src.models import CarListing, CarSearchCriteria


URL_PATTERNS = [
    "https://www.coches.net/ocasion-segunda-mano/{make}*{model}*/",
    "https://www.coches.net/segunda-mano/{make}*{model}*/",
    "https://www.milanuncios.com/coches/{make}-{model}/",
    "https://www.autoscout24.es/vehiculos/{make}-{model}",
    "https://www.wallapop.com/coches/{make}-{model}",
]


def url_for_source(source: str, make: str, model: str) -> str:
    return source.replace("{make}", make.lower()).replace("{model}", model.lower())


def classify_eco_label(raw: str) -> str | None:
    t = raw.lower()
    if "0 emisiones" in t or "zero" in t or "cero" in t:
        return "CERO"
    if any(token in t for token in ["eco", "híbrido", "hibrido"]):
        return "ECO"
    if any(token in t for token in ["c ", "etiqueta c", "clase c", "c(1)"]):
        return "C"
    return None
