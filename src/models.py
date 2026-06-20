from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class EcoLabel(str, Enum):
    C = "C"
    ECO = "ECO"
    CERO = "CERO"


@dataclass(frozen=True)
class CarSearchCriteria:
    """Hard constraints + soft preferences for car search."""
    ideal_length_m: float = 3.80
    acceptable_max_m: float = 4.10
    max_length_m: float = 4.25
    allow_overacceptable_only_if_no_shorter_option: bool = True

    fuel_types_allowed: tuple[str, ...] = (
        "gasolina",
        "diesel",
        "electrico",
        "hibrido",
        "hev",
        "mhev",
    )
    # En pratique: híbrido NO enchufable -> excluir phev/e_power enchufable
    exclude_fuel_substrings: tuple[str, ...] = (
        "enchufable",
        "plug-in",
        "phev",
        "plug_in",
    )
    transmission: str = "automatico"
    eco_labels: tuple[EcoLabel, ...] = (EcoLabel.C, EcoLabel.ECO, EcoLabel.CERO)

    price_max_eur: float = 35000.0
    prefer_new: bool = True
    annual_km: int = 5000
    # Uso casi exclusivamente interurbano rápido -> puntuar etiqueta/consumo
    usage_profile: str = "95% interurbano AP-66/AP-6, 2 viajes Madrid-Oviedo/año"

    def length_score(self, length_m: float) -> float:
        if length_m <= self.ideal_length_m:
            return 1.0
        if length_m <= self.acceptable_max_m:
            return 0.75
        if length_m <= self.max_length_m:
            return 0.25
        return 0.0


@dataclass(frozen=True)
class CarListing:
    url: str
    make: str
    model: str
    year: int
    price_eur: float
    length_m: Optional[float]
    transmission: Optional[str]
    fuel_type: Optional[str]
    eco_label: Optional[EcoLabel]
    is_new: bool
    km: Optional[int]
    seller_name: str
    seller_email: Optional[str]
    seller_phone: Optional[str]
    source: str
    raw_title: str = ""
    notes: str = ""

    def matches_criteria(self, criteria: CarSearchCriteria) -> tuple[bool, list[str]]:
        reasons: list[str] = []
        if self.price_eur > criteria.price_max_eur:
            reasons.append(f"precio {self.price_eur} > {criteria.price_max_eur}")
        if criteria.transmission:
            t = (self.transmission or "").lower()
            if criteria.transmission not in t and t not in criteria.transmission:
                reasons.append("cambio no automático")
        if self.length_m is not None:
            if self.length_m > criteria.max_length_m:
                reasons.append(f"longitud {self.length_m} m")
            elif (
                self.length_m > criteria.acceptable_max_m
                and criteria.allow_overacceptable_only_if_no_shorter_option
            ):
                reasons.append("longitud en rango despreciado por existir opciones mejores")
        if self.fuel_type:
            ft = self.fuel_type.lower()
            if any(sub in ft for sub in criteria.exclude_fuel_substrings):
                reasons.append("combustible excluido: enchufable")
        if self.eco_label and self.eco_label not in criteria.eco_labels:
            reasons.append(f"etiqueta {self.eco_label}")
        return len(reasons) == 0, reasons
