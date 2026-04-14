"""
utils/clasificador.py — Clasifica cada URL en: noticias | datos | archivos | desconocido

La clasificación usa dos niveles:
  1. Análisis de la URL (rápido, sin descargar nada)
  2. Análisis del HTML (si la URL no fue suficiente)
"""

from bs4 import BeautifulSoup

import config
from utils.logger import get_logger

log = get_logger(__name__)

TIPOS = ("noticias", "datos", "archivos", "desconocido")


def clasificar_por_url(url: str) -> str | None:
    """
    Nivel 1: analiza solo la URL.
    Devuelve el tipo si hay coincidencia clara, o None si no es concluyente.
    """
    url_lower = url.lower()

    # Archivos: extensión directa en la URL
    for kw in config.KEYWORDS_ARCHIVOS:
        if kw in url_lower:
            log.debug(f"URL clasificada como 'archivos' (keyword: '{kw}')")
            return "archivos"

    for kw in config.KEYWORDS_NOTICIAS:
        if kw in url_lower:
            log.debug(f"URL clasificada como 'noticias' (keyword: '{kw}')")
            return "noticias"

    for kw in config.KEYWORDS_DATOS:
        if kw in url_lower:
            log.debug(f"URL clasificada como 'datos' (keyword: '{kw}')")
            return "datos"

    return None  # no concluyente


def clasificar_por_html(html: str) -> str:
    """
    Nivel 2: analiza el contenido HTML descargado.
    Devuelve el tipo más probable.
    """
    soup = BeautifulSoup(html, "lxml")

    # Archivos: hay enlaces de descarga
    links = [a.get("href", "").lower() for a in soup.find_all("a", href=True)]
    ext_descarga = (".xlsx", ".xls", ".pdf", ".csv", ".zip")
    if any(l.endswith(ext_descarga) for l in links):
        log.debug("HTML clasificado como 'archivos' (enlaces de descarga detectados)")
        return "archivos"

    # Datos: hay tablas con datos (al menos 3 filas)
    tablas = soup.find_all("table")
    for tabla in tablas:
        filas = tabla.find_all("tr")
        if len(filas) >= 3:
            log.debug("HTML clasificado como 'datos' (tabla con datos detectada)")
            return "datos"

    # Noticias: hay etiquetas semánticas de artículo
    if soup.find("article") or soup.find("main"):
        log.debug("HTML clasificado como 'noticias' (etiquetas article/main detectadas)")
        return "noticias"

    # Noticias: muchos párrafos (texto editorial)
    parrafos = soup.find_all("p")
    if len(parrafos) >= 5:
        log.debug("HTML clasificado como 'noticias' (múltiples párrafos detectados)")
        return "noticias"

    log.debug("HTML clasificado como 'desconocido'")
    return "desconocido"


def clasificar(url: str, html: str | None = None) -> str:
    """
    Clasificación completa: primero por URL, luego por HTML si es necesario.

    Args:
        url:  URL a clasificar
        html: contenido descargado (opcional). Si no se pasa y la URL no es
              concluyente, devuelve 'desconocido'.

    Returns:
        'noticias' | 'datos' | 'archivos' | 'desconocido'
    """
    tipo = clasificar_por_url(url)
    if tipo:
        return tipo

    if html:
        return clasificar_por_html(html)

    log.warning(f"No se pudo clasificar (sin HTML disponible): {url}")
    return "desconocido"