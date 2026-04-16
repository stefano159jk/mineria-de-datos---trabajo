"""
scrapers/noticias.py — Scraper de portales de noticias.

Portales soportados: Andina, El Comercio, La República
Categorías: nacional, deportes, educacion, regional, salud

Flujo por portal:
  1. Acceder a la página de cada categoría
  2. Extraer lista de URLs de noticias
  3. Ingresar a cada noticia
  4. Extraer título, fecha y contenido
  5. Guardar CSV por portal y categoría
"""

import time
import csv
from datetime import date
from pathlib import Path
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

import config
from utils.logger import get_logger
from utils.navegador import acceso_simple, acceso_playwright, detectar_captcha
from utils.parser import extraer_fecha, limpiar_texto

log = get_logger(__name__)

# ─── Configuración de portales ────────────────────────────────────────────────
# Selectores obtenidos inspeccionando el HTML real de cada portal

PORTALES = {
    "rpp": {
        "base": "https://rpp.pe",
        "categorias": {
            "nacional":  "/peru/actualidad",
            "deportes":  "/deportes",
            "educacion": "/ciencia",
            "regional":  "/peru/puno",
            "salud":     "/vital/salud",
        },
        "forzar_playwright": False,
        # Artículos RPP siempre terminan en noticia-XXXXXXX
        "patron_link": "noticia-",
        "sel_titulo": ["h1"],
        "sel_fecha":  ["time"],
        "sel_cuerpo": ["article p"],
        "max_noticias": 10,
    },
    "sinfronteras": {
        "base": "https://diariosinfronteras.com.pe",
        "categorias": {
            "nacional":  "/category/nacional/",
            "deportes":  "/category/deportes/",
            "educacion": "/category/educacion/",
            "regional":  "/category/regionales/",
            "salud":     "/category/salud/",
        },
        "forzar_playwright": False,
        # Artículos siguen patrón /YYYY/MM/DD/slug/
        "filtro_path_segmentos": 4,
        "sel_titulo": ["h1"],
        "sel_fecha":  ["time", "span.date", "span.fecha"],
        "sel_cuerpo": ["div.content p", "div.entry-content p", "article p"],
        "max_noticias": 10,
    },
    "larepublica": {
        "base": "https://larepublica.pe",
        "categorias": {
            "nacional":  "/politica/",
            "deportes":  "/deportes/",
            "educacion": "/sociedad/",
            "regional":  "/regiones/",
            "salud":     "/sociedad/salud/",
        },
        "forzar_playwright": False,
        # Selector real: ListSection_list__section--item__zeP_z
        # Links de artículos siguen el patrón /seccion/YYYY/MM/DD/slug-hnews-XXXXXX
        "patron_link": "hnews-",
        "sel_titulo": ["h1", "h1.title", "h1.entry-title"],
        "sel_fecha":  ["time", "span.date", "span.published"],
        "sel_cuerpo": ["div.cont-text p", "div.article-body p", "article p"],
        "max_noticias": 10,
    },
}


# ─── Helpers internos ─────────────────────────────────────────────────────────

def _obtener_html(url: str, forzar_playwright: bool = False,
                  esperar_selector: str | None = None) -> str | None:
    """Descarga HTML con el método adecuado, con fallback automático a Playwright."""
    if forzar_playwright:
        return acceso_playwright(url, esperar_selector=esperar_selector)

    html = acceso_simple(url)
    if html is None or detectar_captcha(html):
        log.warning(f"Requests falló → reintentando con Playwright: {url}")
        html = acceso_playwright(url, esperar_selector=esperar_selector)
    return html


def _primer_texto(soup: BeautifulSoup, selectores: list[str]) -> str:
    """Prueba selectores CSS en orden, devuelve el primero no vacío."""
    for sel in selectores:
        try:
            tag = soup.select_one(sel)
            if tag:
                texto = limpiar_texto(tag.get_text(separator=" "))
                if texto:
                    return texto
        except Exception:
            continue
    return ""


def _extraer_parrafos(soup: BeautifulSoup, selectores: list[str]) -> str:
    """Extrae y une todos los párrafos encontrados con los selectores."""
    for sel in selectores:
        try:
            tags = soup.select(sel)
            parrafos = [limpiar_texto(t.get_text(separator=" "))
                        for t in tags if len(t.get_text(strip=True)) > 40]
            if parrafos:
                return " ".join(parrafos)
        except Exception:
            continue
    return ""


def _normalizar_url(href: str, base: str) -> str:
    """Convierte href relativo en URL absoluta."""
    if href.startswith("http"):
        return href
    return urljoin(base, href)


def _es_articulo(url: str, cfg: dict) -> bool:
    """
    Decide si una URL es un artículo real según la config del portal.
    Usa patron_link si está definido, o filtro_path_segmentos si no.
    """
    path = urlparse(url).path

    # Filtrar extensiones no HTML
    if path.endswith((".jpg", ".png", ".pdf", ".css", ".js", ".gif", ".webp")):
        return False

    # Filtrar URLs externas
    base_domain = urlparse(cfg["base"]).netloc
    url_domain = urlparse(url).netloc
    if url_domain and url_domain != base_domain:
        return False

    # Filtrar parámetros UTM (son links de marketing, no artículos)
    if "utm_" in url:
        return False

    # Usar patrón específico del portal si está definido
    if "patron_link" in cfg:
        return cfg["patron_link"] in url

    # Usar filtro por cantidad de segmentos del path
    min_segmentos = cfg.get("filtro_path_segmentos", 3)
    segmentos = [s for s in path.split("/") if s]
    if len(segmentos) < min_segmentos:
        return False

    # El último segmento debe tener texto (slug), no solo números
    ultimo = segmentos[-1] if segmentos else ""
    if ultimo.isdigit():
        return False

    return True


# ─── Extracción de links desde página de listado ──────────────────────────────

def _extraer_links_elcomercio(html: str, cfg: dict) -> list[str]:
    """
    Estrategia específica para El Comercio.
    Busca dentro de div.story-item--row el primer <a> con path de artículo.
    """
    soup = BeautifulSoup(html, "lxml")
    urls = []
    vistos = set()

    # Buscar contenedores story-item
    contenedores = soup.select("div.story-item--row")
    log.debug(f"El Comercio: {len(contenedores)} story-items encontrados")

    for item in contenedores:
        # Buscar todos los <a> dentro del contenedor
        for a in item.find_all("a", href=True):
            href = _normalizar_url(a["href"], cfg["base"])
            if href not in vistos and _es_articulo(href, cfg):
                urls.append(href)
                vistos.add(href)
                break  # solo el primer link válido por contenedor

    # Fallback: si no encontró nada con story-item, buscar por patrón de path
    if not urls:
        log.debug("El Comercio: fallback a búsqueda por path")
        for a in soup.find_all("a", href=True):
            href = _normalizar_url(a["href"], cfg["base"])
            if href not in vistos and _es_articulo(href, cfg):
                urls.append(href)
                vistos.add(href)

    log.info(f"El Comercio: {len(urls)} artículos encontrados")
    return urls


def _extraer_links_generico(html: str, base_url: str, cfg: dict) -> list[str]:
    """
    Estrategia genérica: busca todos los <a> que coincidan con el patrón
    del portal (patron_link o filtro_path_segmentos).
    """
    soup = BeautifulSoup(html, "lxml")
    urls = []
    vistos = set()

    for a in soup.find_all("a", href=True):
        href = _normalizar_url(a["href"], cfg["base"])
        if href not in vistos and _es_articulo(href, cfg):
            urls.append(href)
            vistos.add(href)

    log.info(f"Links encontrados: {len(urls)} en {base_url}")
    return urls


def _extraer_links_listado(html: str, base_url: str, nombre: str,
                            cfg: dict) -> list[str]:
    """Despacha al extractor correcto según el portal."""
    if nombre == "elcomercio":
        return _extraer_links_elcomercio(html, cfg)
    return _extraer_links_generico(html, base_url, cfg)


# ─── Extracción de artículo individual ───────────────────────────────────────

def _extraer_articulo(url: str, cfg: dict) -> dict | None:
    """Descarga y extrae título, fecha y contenido de un artículo."""
    html = _obtener_html(url, forzar_playwright=cfg.get("forzar_playwright", False))
    if not html:
        return None

    soup = BeautifulSoup(html, "lxml")
    titulo  = _primer_texto(soup, cfg["sel_titulo"])
    fecha   = extraer_fecha(soup)
    cuerpo  = _extraer_parrafos(soup, cfg["sel_cuerpo"])

    if not titulo and not cuerpo:
        log.warning(f"Artículo vacío: {url}")
        return None

    # Imagen principal (og:image)
    imagen_url = ""
    for meta in soup.find_all("meta"):
        prop = meta.get("property", "") or meta.get("name", "")
        if prop in ("og:image", "twitter:image"):
            imagen_url = meta.get("content", "").strip()
            if imagen_url:
                break

    return {
        "titulo":    titulo    or "Sin título",
        "fecha":     fecha     or "Sin fecha",
        "contenido": cuerpo    or "Sin contenido",
        "imagen_url": imagen_url,
        "url":       url,
    }


# ─── Scraping completo de un portal ──────────────────────────────────────────

def scrapear_portal(nombre: str,
                    categorias: list[str] | None = None,
                    solo_hoy: bool = False) -> dict[str, list[dict]]:
    """
    Scrapea un portal completo.

    Args:
        nombre:     'rpp' | 'sinfronteras' | 'larepublica'
        categorias: lista de categorías. None = todas.
        solo_hoy:   si True, filtra solo noticias del día de hoy.

    Returns:
        { categoria: [lista de artículos] }
    """
    if nombre not in PORTALES:
        log.error(f"Portal desconocido: '{nombre}'")
        return {}

    cfg = PORTALES[nombre]
    cats_a_scrapear = categorias or list(cfg["categorias"].keys())

    log.info(f"=== Iniciando scraping: {nombre.upper()} ===")
    log.info(f"Categorías: {cats_a_scrapear}")

    resultado: dict[str, list[dict]] = {}

    for categoria in cats_a_scrapear:
        if categoria not in cfg["categorias"]:
            log.warning(f"Categoría '{categoria}' no configurada para {nombre}")
            continue

        url_cat = cfg["base"] + cfg["categorias"][categoria]
        log.info(f"[{nombre}] '{categoria}' → {url_cat}")

        # 1. Descargar listado
        html_lista = _obtener_html(
            url_cat,
            forzar_playwright=cfg.get("forzar_playwright", False),
            esperar_selector=cfg.get("esperar_selector"),
        )
        if not html_lista:
            log.error(f"No se pudo acceder al listado de '{categoria}'")
            resultado[categoria] = []
            continue

        # 2. Extraer links
        links = _extraer_links_listado(html_lista, url_cat, nombre, cfg)
        links = links[:cfg["max_noticias"]]

        if not links:
            log.warning(f"Sin links de noticias en '{categoria}' ({nombre})")
            resultado[categoria] = []
            continue

        # 3. Scrapear cada artículo
        articulos = []
        for i, url_art in enumerate(links, 1):
            log.info(f"  [{i}/{len(links)}] {url_art}")
            art = _extraer_articulo(url_art, cfg)
            if art:
                art["categoria"] = categoria
                art["portal"]    = nombre
                articulos.append(art)
            time.sleep(config.PAUSA_ENTRE_URLS)

        # Filtrar por fecha de hoy si se solicitó
        if solo_hoy:
            hoy = date.today().strftime("%Y-%m-%d")
            antes = len(articulos)
            articulos = [a for a in articulos if hoy in a.get("fecha", "")]
            log.info(f"  Filtro hoy ({hoy}): {antes} → {len(articulos)} artículos")

        resultado[categoria] = articulos
        log.info(f"  → {len(articulos)} artículos en '{categoria}'")
        time.sleep(config.PAUSA_ENTRE_URLS)

    return resultado


# ─── Guardar resultados ───────────────────────────────────────────────────────

def guardar_noticias(datos: dict[str, list[dict]], nombre_portal: str) -> Path:
    """
    Guarda las noticias como .xlsx formateado dentro de output/noticias/{portal}/
    Un archivo Excel por portal, una hoja por categoría.
    """
    carpeta = config.NOTICIAS_DIR / nombre_portal
    carpeta.mkdir(parents=True, exist_ok=True)

    archivo = carpeta / f"{nombre_portal}_noticias.xlsx"
    wb = openpyxl.Workbook()
    wb.remove(wb.active)  # eliminar hoja vacía por defecto

    # Estilos
    color_header    = "1F4E79"   # azul oscuro
    color_fila_par  = "DCE6F1"   # azul muy claro
    color_fila_impar = "FFFFFF"  # blanco

    font_header = Font(name="Arial", bold=True, color="FFFFFF", size=11)
    font_normal = Font(name="Arial", size=10)
    font_url    = Font(name="Arial", size=10, color="0563C1", underline="single")

    fill_header   = PatternFill("solid", fgColor=color_header)
    fill_par      = PatternFill("solid", fgColor=color_fila_par)
    fill_impar    = PatternFill("solid", fgColor=color_fila_impar)

    alin_header   = Alignment(horizontal="center", vertical="center", wrap_text=True)
    alin_centro   = Alignment(horizontal="center", vertical="top")
    alin_texto    = Alignment(horizontal="left",   vertical="top", wrap_text=True)

    borde_fino = Border(
        left=Side(style="thin", color="B8CCE4"),
        right=Side(style="thin", color="B8CCE4"),
        top=Side(style="thin", color="B8CCE4"),
        bottom=Side(style="thin", color="B8CCE4"),
    )

    COLUMNAS = [
        ("N°",        5),
        ("Portal",    12),
        ("Categoría", 13),
        ("Título",    45),
        ("Fecha",     13),
        ("Contenido", 80),
        ("Imagen URL", 40),
        ("URL",       50),
    ]
    CAMPOS = ["_num", "portal", "categoria", "titulo", "fecha", "contenido", "imagen_url", "url"]

    total = 0

    for categoria, articulos in datos.items():
        if not articulos:
            continue

        # Nombre de hoja legible
        nombre_hoja = categoria.capitalize()[:31]
        ws = wb.create_sheet(title=nombre_hoja)

        # Fila de encabezado
        ws.row_dimensions[1].height = 28
        for col_idx, (nombre_col, ancho) in enumerate(COLUMNAS, start=1):
            col_letra = get_column_letter(col_idx)
            ws.column_dimensions[col_letra].width = ancho
            cell = ws.cell(row=1, column=col_idx, value=nombre_col)
            cell.font      = font_header
            cell.fill      = fill_header
            cell.alignment = alin_header
            cell.border    = borde_fino

        # Filas de datos
        for fila_idx, art in enumerate(articulos, start=2):
            fill_fila = fill_par if fila_idx % 2 == 0 else fill_impar
            ws.row_dimensions[fila_idx].height = 80

            valores = [
                fila_idx - 1,
                art.get("portal", ""),
                art.get("categoria", ""),
                art.get("titulo", ""),
                art.get("fecha", ""),
                art.get("contenido", ""),
                art.get("imagen_url", ""),
                art.get("url", ""),
            ]

            for col_idx, valor in enumerate(valores, start=1):
                cell = ws.cell(row=fila_idx, column=col_idx, value=valor)
                cell.fill   = fill_fila
                cell.border = borde_fino

                # Alineación según columna
                if col_idx in (1, 2, 3, 5):   # N°, Portal, Cat, Fecha → centrado
                    cell.font      = font_normal
                    cell.alignment = alin_centro
                elif col_idx in (7, 8):        # Imagen URL, URL → enlace azul
                    cell.font      = font_url
                    cell.alignment = alin_texto
                else:                          # Título, Contenido → texto con wrap
                    cell.font      = font_normal
                    cell.alignment = alin_texto

        # Inmovilizar fila de encabezado
        ws.freeze_panes = "A2"

        total += len(articulos)
        log.info(f"Hoja '{nombre_hoja}': {len(articulos)} noticias")

    wb.save(archivo)
    log.info(f"Excel guardado: {archivo} ({total} noticias en total)")
    return carpeta


def scrapear_y_guardar(nombre: str,
                       categorias: list[str] | None = None) -> Path | None:
    """Scraping + guardado en un solo paso."""
    datos = scrapear_portal(nombre, categorias)
    if not any(datos.values()):
        log.warning(f"No se extrajeron noticias de '{nombre}'")
        return None
    return guardar_noticias(datos, nombre)