from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import Optional

import requests
from bs4 import BeautifulSoup

from src.models import EcoLabel


HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/127.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
}


@dataclass
class PageResult:
    url: str
    ok: bool
    html: str = ""
    error: str = ""


def fetch_page(url: str, *, timeout: int = 20) -> PageResult:
    try:
        r = requests.get(url, headers=HEADERS, timeout=timeout)
        if r.status_code >= 400:
            return PageResult(url=url, ok=False, error=f"HTTP {r.status_code}")
        if "captcha" in r.text.lower() or "cloudflare" in r.text.lower():
            return PageResult(url=url, ok=False, error="Probable CAPTCHA o bloqueo")
        return PageResult(url=url, ok=True, html=r.text)
    except Exception as e:
        return PageResult(url=url, ok=False, error=str(e))


BRAND_TO_MAKE = {
    "seat": "seat",
    "dacia": "dacia",
    "hyundai": "hyundai",
    "kia": "kia",
    "toyota": "toyota",
    "suzuki": "suzuki",
    "renault": "renault",
    "skoda": "skoda",
    "peugeot": "peugeot",
    "citroen": "citroen",
    "vw": "volkswagen",
    "volkswagen": "volkswagen",
    "cupra": "cupra",
    "mg": "mg",
    "fiat": "fiat",
    "opel": "opel",
    "ford": "ford",
    "honda": "honda",
    "mazda": "mazda",
    "nissan": "nissan",
    "lexus": "lexus",
    "bmw": "bmw",
    "mercedes-benz": "mercedes-benz",
    "audi": "audi",
}

URL_TEMPLATES = {
    "coches_net": "https://www.coches.net/segunda-mano/{make}.htm",
    "autoscout24": "https://www.autoscout24.es/lst/{make}?sort=price_asc",
    "milanuncios": "https://www.milanuncios.com/coches/{make}/",
    "wallapop": "https://es.wallapop.com/search?keywords={make}%20coche",
}


def clean_price(text: str) -> Optional[float]:
    txt = text.lower().replace("€", "").replace("eur", "")
    txt = re.sub(r"[^0-9,\.\s\-]", "", txt).strip()
    txt = txt.replace(" ", "")
    if not txt:
        return None
    txt = txt.replace(".", "").replace(",", ".")
    try:
        return float(txt)
    except ValueError:
        return None


def extract_items_from_coches_net(soup: BeautifulSoup) -> list[dict]:
    items: list[dict] = []
    for card in soup.select("article"):
        link = card.find("a", href=True)
        if not link:
            continue
        title = card.get_text(" ", strip=True)
        items.append({"title": title, "url": "https://www.coches.net" + link["href"], "source": "coches.net"})
    return items


def extract_items_from_autoscout24(soup: BeautifulSoup) -> list[dict]:
    items: list[dict] = []
    for card in soup.select("[data-testid='search-sdk-card']"):
        title_el = card.select_one("h2, .Title")
        link_el = card.find("a", href=True)
        title = title_el.get_text(" ", strip=True) if title_el else ""
        url = "https://www.autoscout24.es" + link_el["href"] if link_el else ""
        items.append({"title": title, "url": url, "source": "autoscout24"})
    return items


def search_candidates(brands: list[str], max_responses_per_brand: int = 8) -> list[dict]:
    candidates: list[dict] = []
    for brand in brands:
        key = brand.strip().lower()
        make = BRAND_TO_MAKE.get(key, key)
        seen: set[str] = set()
        for name, tpl in URL_TEMPLATES.items():
            url = tpl.format(make=make)
            res = fetch_page(url=url, timeout=25)
            if not res.ok:
                continue
            if name == "coches_net":
                items = extract_items_from_coches_net(BeautifulSoup(res.html, "html.parser"))
            elif name == "autoscout24":
                items = extract_items_from_autoscout24(BeautifulSoup(res.html, "html.parser"))
            else:
                items = []
            for it in items:
                if it["url"] not in seen:
                    seen.add(it["url"])
                    candidates.append(it)
                if len(candidates) >= max_responses_per_brand * len(URL_TEMPLATES):
                    break
            if len(candidates) >= max_responses_per_brand * len(URL_TEMPLATES):
                break
    return candidates
