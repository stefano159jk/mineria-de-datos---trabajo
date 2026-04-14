"""
utils/parser.py — Helpers de extracción y limpieza de HTML.

Funciones reutilizables por todos los scrapers.
"""

import re
import pandas as pd
from bs4 import BeautifulSoup, Tag

from utils.logger import get_logger

log = get_logger(__name__)


# ─── Texto ────────────────────────────────────────────────────────────────────

def limpiar_texto(texto: str | None) -> str:
    """Elimina espacios múltiples, saltos de línea redundantes y caracteres raros."""
    if not texto:
        return ""
    texto = re.sub(r"\s+", " ", texto)
    texto = texto.strip()
    return texto


def extraer_texto(tag: Tag | None) -> str:
    """Extrae texto limpio de un Tag de BeautifulSoup."""
    if tag is None:
        return ""
    return limpiar_texto(tag.get_text(separator=" "))


# ─── Tablas HTML → DataFrame ─────────────────────────────────────────────────

def tabla_a_dataframe(soup: BeautifulSoup, indice: int = 0) -> pd.DataFrame | None:
    """
    Extrae la tabla número `indice` del HTML y la convierte en DataFrame.
    Devuelve None si no hay tablas o el índice está fuera de rango.
    """
    tablas = soup.find_all("table")
    if not tablas:
        log.warning("No se encontraron tablas <table> en el HTML")
        return None
    if indice >= len(tablas):
        log.warning(f"Índice {indice} fuera de rango (hay {len(tablas)} tablas)")
        return None

    try:
        # pandas puede leer HTML directamente
        dfs = pd.read_html(str(tablas[indice]), flavor="lxml")
        if dfs:
            df = dfs[0]
            log.info(f"Tabla extraída: {df.shape[0]} filas × {df.shape[1]} columnas")
            return df
    except Exception as e:
        log.error(f"Error al parsear tabla: {e}", exc_info=True)
    return None


def todas_las_tablas(soup: BeautifulSoup) -> list[pd.DataFrame]:
    """Extrae TODAS las tablas del HTML como lista de DataFrames."""
    tablas = soup.find_all("table")
    resultados = []
    for i, tabla in enumerate(tablas):
        try:
            dfs = pd.read_html(str(tabla), flavor="lxml")
            if dfs:
                resultados.append(dfs[0])
                log.debug(f"Tabla {i}: {dfs[0].shape[0]}f × {dfs[0].shape[1]}c")
        except Exception:
            pass
    log.info(f"Total tablas extraídas: {len(resultados)}")
    return resultados


# ─── Links ────────────────────────────────────────────────────────────────────

def extraer_links(soup: BeautifulSoup, base_url: str = "") -> list[dict]:
    """
    Extrae todos los <a href> del HTML.
    Devuelve lista de dicts con 'texto' y 'url'.
    """
    links = []
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if not href or href.startswith("#"):
            continue
        # Completar URLs relativas
        if href.startswith("/") and base_url:
            from urllib.parse import urlparse
            parsed = urlparse(base_url)
            href = f"{parsed.scheme}://{parsed.netloc}{href}"
        links.append({
            "texto": limpiar_texto(a.get_text()),
            "url": href,
        })
    return links


def filtrar_links_descarga(links: list[dict]) -> list[dict]:
    """
    Filtra los links que apuntan a archivos descargables
    (.xlsx, .xls, .pdf, .csv, .zip).
    """
    extensiones = (".xlsx", ".xls", ".pdf", ".csv", ".zip", ".rar")
    return [l for l in links if l["url"].lower().endswith(extensiones)]


# ─── Meta / fecha ─────────────────────────────────────────────────────────────

def extraer_fecha(soup: BeautifulSoup) -> str:
    """
    Intenta extraer la fecha de publicación de un artículo.
    Busca en meta tags, atributos time y texto visible.
    """
    # 1. <meta property="article:published_time" ...>
    for attr in ("article:published_time", "og:updated_time", "datePublished"):
        meta = soup.find("meta", property=attr) or soup.find("meta", itemprop=attr)
        if meta and meta.get("content"):
            return meta["content"][:10]

    # 2. <time datetime="...">
    time_tag = soup.find("time")
    if time_tag:
        return time_tag.get("datetime", time_tag.get_text())[:10]

    # 3. Patrón de fecha en el texto (DD/MM/YYYY o YYYY-MM-DD)
    patron = re.compile(r"\b(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})\b")
    match = patron.search(soup.get_text())
    if match:
        return match.group(0)

    return ""