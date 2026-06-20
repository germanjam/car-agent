from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import requests
from bs4 import BeautifulSoup, Tag

from src.models import CarListing, EcoLabel

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/128.0 Safari/537.36",
    "Accept-Language": "es-ES,es;q=0.9",
}


@dataclass(frozen=True)
class BrandCatalogConfig:
    brand: str
    oem_search_url: str
    vendor_path: str = ""
    listing_selector_primary: str = ""
    listing_selector_fallback: str = ""
    title_selector: str = ""
    url_selector: str = ""
    price_selector: str = ""
    price_regex: str = r"(\d[\d\.]*\s?€)"


SUMMARY_FILE = Path("summary.txt")
RAW_RESULTS_FILE = Path("raw_results.json")


def _safe_get(soup: BeautifulSoup, selector: str) -> Tag | None:
    if not selector:
        return None
    return soup.select_one(selector)


def _normalize_text(value: Tag | str) -> str:
    if value is None:
        return ""
    if isinstance(value, Tag):
        return value.get_text(" ", strip=True)
    return str(value).strip()


def _normalize_href(value: Tag | None) -> str:
    if value is None:
        return ""
    href = value.get("href", "") if value else ""
    return href.strip()


def extract_price(text: str, regex: str = r"(\d[\d\.]*\s?€)") -> float | None:
    import re
    m = re.search(regex, text)
    if not m:
        return None
    raw = m.group(1)
    raw = raw.replace("€", "").replace(".", "").replace(",", ".").replace(" ", "")
    try:
        return float(raw)
    except ValueError:
        return None


CATALOG_FALLBACKS: dict[str, BrandCatalogConfig] = {
    "seat": BrandCatalogConfig("seat", "https://www.seat.es/concesionarios-y-ofertas-coches/"),
    "dacia": BrandCatalogConfig("dacia", "https://www.dacia.es/concesionarios/"),
    "hyundai": BrandCatalogConfig("hyundai", "https://www.hyundai.com/es/es/"),
    "kia": BrandCatalogConfig("kia", "https://www.kia.com/es/"),
    "toyota": BrandCatalogConfig("toyota", "https://www.toyota.es/"),
    "suzuki": BrandCatalogConfig("suzuki", "https://www.suzuki-auto.es/"),
    "renault": BrandCatalogConfig("renault", "https://www.renault.es/concesionarios/"),
    "skoda": BrandCatalogConfig("skoda", "https://www.skoda.es/"),
    "peugeot": BrandCatalogConfig("peugeot", "https://www.peugeot.es/"),
    "citroen": BrandCatalogConfig("citroen", "https://www.citroen.es/"),
    "vw": BrandCatalogConfig("vw", "https://www.volkswagen.es/"),
    "volkswagen": BrandCatalogConfig("volkswagen", "https://www.volkswagen.es/"),
    "cupra": BrandCatalogConfig("cupra", "https://www.cupraofficial.es/"),
    "mg": BrandCatalogConfig("mg", "https://www.mg-motor.es/"),
    "fiat": BrandCatalogConfig("fiat", "https://www.fiat.es/"),
    "opel": BrandCatalogConfig("opel", "https://www.opel.es/"),
    "ford": BrandCatalogConfig("ford", "https://www.ford.es/"),
    "honda": BrandCatalogConfig("honda", "https://www.honda.es/"),
    "mazda": BrandCatalogConfig("mazda", "https://www.mazda.es/"),
    "nissan": BrandCatalogConfig("nissan", "https://www.nissan.es/"),
    "lexus": BrandCatalogConfig("lexus", "https://www.lexus.es/"),
    "bmw": BrandCatalogConfig("bmw", "https://www.bmw.es/"),
    "mercedes-benz": BrandCatalogConfig("mercedes-benz", "https://www.mercedes-benz.es/"),
    "audi": BrandCatalogConfig("audi", "https://www.audi.es/"),
}


def oem_urls(brands: Iterable[str], country_suffix: str = "es") -> list[str]:
    seen: list[str] = []
    for brand in brands:
        brand = brand.strip().lower()
        cfg = CATALOG_FALLBACKS.get(brand)
        if cfg is None:
            cfg = BrandCatalogConfig(brand, f"https://www.{brand}.{country_suffix}/")
        seen.append(cfg.oem_search_url)
    return seen


def fetch_oem_page(url: str, timeout: int = 30) -> dict:
    try:
        r = requests.get(url, headers=HEADERS, timeout=timeout, allow_redirects=True)
        if r.status_code >= 400:
            return {"url": url, "ok": False, "error": f"HTTP {r.status_code}", "text": ""}
        return {"url": url, "ok": True, "text": r.text, "final_url": r.url}
    except Exception as exc:
        return {"url": url, "ok": False, "error": str(exc), "text": ""}


def parse_oem_page_for_ofertas(text: str, brand: str, source_label: str = "web oficial") -> list[dict]:
    soup = BeautifulSoup(text, "html.parser")
    out: list[dict] = []
    for a in soup.find_all("a", href=True):
        title = a.get_text(" ", strip=True)
        if not title:
            continue
        href = a["href"].strip()
        text_mix = (title + " " + href).lower()
        if any(tok in text_mix for tok in ["oferta", "promoción", "km0", "nuevo", "kaufen", "ofer"]):
            out.append({
                "title": title,
                "url": href if href.startswith("http") else f"https://{brand}.es{href}",
                "source": f"{brand} {source_label}",
            })
    return out[:30]


def save_raw(items: list[dict]) -> None:
    RAW_RESULTS_FILE.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")


def save_summary(criteria: dict, items: list[dict]) -> None:
    lines = [
        "# Resumen de prefiltrado web",
        "",
        "## Criterios",
        json.dumps(criteria, ensure_ascii=False, indent=2),
        "",
        "## Conteo",
        f"- URLs candidatas: {len(items)}",
        "",
        "## Muestras",
    ]
    for it in items[:20]:
        lines.append(f"- [{it.get('source','')}] {it.get('title','')} => {it.get('url','')}")
    SUMMARY_FILE.write_text("\n".join(lines), encoding="utf-8")
