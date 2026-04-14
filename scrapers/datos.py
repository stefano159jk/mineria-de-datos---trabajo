"""
scrapers/datos.py — Scraper de datos estructurados, archivos e imágenes.

Funciones principales:
  - scrapear_datos()     → extrae tablas HTML y las guarda como .xlsx
  - descargar_archivos() → descarga Excel/PDF/CSV detectados en la página
  - descargar_imagen_principal() → descarga la imagen og:image de un artículo
  - procesar_url_datos() → flujo completo para una URL de datos

Portales soportados: INEI, SENAMHI, cualquier portal con tablas o descargas.
"""

import time
import re
import requests
from pathlib import Path
from urllib.parse import urljoin, urlparse, unquote

import pandas as pd
from io import StringIO
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from bs4 import BeautifulSoup

import config
from utils.logger import get_logger
from utils.navegador import acceso_simple, acceso_playwright, detectar_captcha
from utils.parser import limpiar_texto

log = get_logger(__name__)


# ─── Configuración de portales de datos ──────────────────────────────────────

PORTALES_DATOS = {
    "inei": {
        "base": "https://www.inei.gob.pe",
        "urls": [
            "https://www.inei.gob.pe/estadisticas/indice-tematico/poblacion-y-vivienda/",
            "https://www.inei.gob.pe/estadisticas/indice-tematico/economia/",
            "https://www.inei.gob.pe/estadisticas/indice-tematico/sociales/",
        ],
        "forzar_playwright": True,
    },
    "senamhi": {
        "base": "https://www.senamhi.gob.pe",
        "urls": [
            "https://www.senamhi.gob.pe/main.php?dp=lima&p=pronostico-detalle-localidad",
            "https://www.senamhi.gob.pe/main.php?p=descarga-datos-historicos",
        ],
        "forzar_playwright": False,
    },
}

# Extensiones de archivos descargables
EXT_DESCARGA = (".xlsx", ".xls", ".pdf", ".csv", ".zip", ".rar", ".docx")


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _obtener_html(url: str, forzar_playwright: bool = False) -> str | None:
    html = None
    if not forzar_playwright:
        html = acceso_simple(url)
        if html is None or detectar_captcha(html):
            log.warning(f"Requests falló → reintentando con Playwright: {url}")
            html = acceso_playwright(url)
    else:
        html = acceso_playwright(url)
    return html


def _nombre_archivo_limpio(url: str, prefijo: str = "") -> str:
    """Genera un nombre de archivo limpio a partir de una URL."""
    path = unquote(urlparse(url).path)
    nombre = Path(path).name
    # Limpiar caracteres no permitidos en Windows
    nombre = re.sub(r'[<>:"/\\|?*]', '_', nombre)
    if prefijo:
        nombre = f"{prefijo}_{nombre}"
    return nombre[:120]  # limitar longitud


# ─── Extracción de tablas HTML ────────────────────────────────────────────────

def extraer_tablas_html(html: str, url: str) -> list[pd.DataFrame]:
    """
    Extrae todas las tablas HTML con al menos 2 filas y 2 columnas.
    Devuelve lista de DataFrames.
    """
    soup = BeautifulSoup(html, "lxml")
    tablas_raw = soup.find_all("table")
    dataframes = []

    for i, tabla in enumerate(tablas_raw):
        try:
            dfs = pd.read_html(StringIO(str(tabla)))
            if not dfs:
                continue
            df = dfs[0]
            # Filtrar tablas muy pequeñas (menús, layouts)
            if df.shape[0] < 2 or df.shape[1] < 2:
                continue
            # Filtrar tablas con demasiados NaN (probablemente layout)
            ratio_nan = df.isnull().sum().sum() / (df.shape[0] * df.shape[1])
            if ratio_nan > 0.7:
                continue
            dataframes.append(df)
            log.debug(f"Tabla {i}: {df.shape[0]}f × {df.shape[1]}c")
        except Exception as e:
            log.debug(f"Error parseando tabla {i}: {e}")
            continue

    log.info(f"Tablas válidas encontradas: {len(dataframes)} en {url}")
    return dataframes


def guardar_tablas_xlsx(dataframes: list[pd.DataFrame], nombre_base: str,
                        url_origen: str) -> Path | None:
    """
    Guarda las tablas en un .xlsx formateado.
    Una hoja por tabla. Devuelve la ruta del archivo.
    """
    if not dataframes:
        return None

    carpeta = config.DATOS_DIR
    carpeta.mkdir(parents=True, exist_ok=True)
    archivo = carpeta / f"{nombre_base}.xlsx"

    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    # Estilos
    font_header  = Font(name="Arial", bold=True, color="FFFFFF", size=11)
    font_normal  = Font(name="Arial", size=10)
    fill_header  = PatternFill("solid", fgColor="1F4E79")
    fill_par     = PatternFill("solid", fgColor="DCE6F1")
    fill_impar   = PatternFill("solid", fgColor="FFFFFF")
    alin_header  = Alignment(horizontal="center", vertical="center", wrap_text=True)
    alin_centro  = Alignment(horizontal="center", vertical="center")
    alin_texto   = Alignment(horizontal="left",   vertical="center", wrap_text=True)
    borde        = Border(
        left=Side(style="thin", color="B8CCE4"),
        right=Side(style="thin", color="B8CCE4"),
        top=Side(style="thin", color="B8CCE4"),
        bottom=Side(style="thin", color="B8CCE4"),
    )

    for idx, df in enumerate(dataframes, start=1):
        nombre_hoja = f"Tabla_{idx}"
        ws = wb.create_sheet(title=nombre_hoja)

        # Fila de metadatos
        ws.cell(row=1, column=1, value=f"Fuente: {url_origen}")
        ws.cell(row=1, column=1).font = Font(name="Arial", italic=True,
                                             color="595959", size=9)
        ws.merge_cells(start_row=1, start_column=1,
                       end_row=1, end_column=max(df.shape[1], 2))

        # Encabezados (fila 2)
        ws.row_dimensions[2].height = 28
        for col_idx, col_nombre in enumerate(df.columns, start=1):
            cell = ws.cell(row=2, column=col_idx, value=str(col_nombre))
            cell.font      = font_header
            cell.fill      = fill_header
            cell.alignment = alin_header
            cell.border    = borde

        # Datos
        for fila_idx, (_, fila) in enumerate(df.iterrows(), start=3):
            fill_fila = fill_par if fila_idx % 2 == 0 else fill_impar
            ws.row_dimensions[fila_idx].height = 18

            for col_idx, valor in enumerate(fila, start=1):
                cell = ws.cell(row=fila_idx, column=col_idx, value=valor)
                cell.fill   = fill_fila
                cell.border = borde
                cell.font   = font_normal
                # Números → centrado, texto → alineado izquierda
                if isinstance(valor, (int, float)):
                    cell.alignment = alin_centro
                else:
                    cell.alignment = alin_texto

        # Ajustar ancho de columnas automáticamente
        for col_idx, col_nombre in enumerate(df.columns, start=1):
            col_letra = get_column_letter(col_idx)
            max_len = max(
                len(str(col_nombre)),
                df.iloc[:, col_idx-1].astype(str).str.len().max() if len(df) > 0 else 10
            )
            ws.column_dimensions[col_letra].width = min(max_len + 4, 50)

        ws.freeze_panes = "A3"

    wb.save(archivo)
    log.info(f"Tablas guardadas: {archivo} ({len(dataframes)} hojas)")
    return archivo


# ─── Descarga de archivos ─────────────────────────────────────────────────────

def detectar_links_descarga(html: str, base_url: str) -> list[dict]:
    """
    Detecta todos los enlaces de descarga en el HTML.
    Devuelve lista de dicts con 'nombre', 'url', 'extension'.
    """
    soup = BeautifulSoup(html, "lxml")
    links = []
    vistos = set()

    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if not href:
            continue

        # Completar URLs relativas
        if not href.startswith("http"):
            href = urljoin(base_url, href)

        if href in vistos:
            continue

        ext = Path(urlparse(href).path).suffix.lower()
        if ext in EXT_DESCARGA:
            links.append({
                "nombre": limpiar_texto(a.get_text()) or Path(href).name,
                "url":    href,
                "extension": ext,
            })
            vistos.add(href)

    log.info(f"Links de descarga detectados: {len(links)} en {base_url}")
    return links


def descargar_archivo(url: str, carpeta_destino: Path,
                      nombre_custom: str | None = None) -> Path | None:
    """
    Descarga un archivo desde una URL y lo guarda en carpeta_destino.
    Devuelve la ruta del archivo descargado, o None si falla.
    """
    carpeta_destino.mkdir(parents=True, exist_ok=True)
    nombre = nombre_custom or _nombre_archivo_limpio(url)
    if not nombre:
        nombre = "archivo_descargado"

    destino = carpeta_destino / nombre

    # No re-descargar si ya existe
    if destino.exists():
        log.info(f"Ya existe, omitiendo: {destino.name}")
        return destino

    try:
        log.info(f"Descargando: {url}")
        resp = requests.get(
            url,
            headers=config.HEADERS,
            timeout=config.REQUEST_TIMEOUT * 2,
            stream=True,
        )
        resp.raise_for_status()

        with open(destino, "wb") as f:
            for chunk in resp.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)

        tamanio_kb = destino.stat().st_size // 1024
        log.info(f"Descargado: {destino.name} ({tamanio_kb} KB)")
        return destino

    except Exception as e:
        log.error(f"Error descargando {url}: {e}")
        if destino.exists():
            destino.unlink()
        return None


def descargar_todos_archivos(html: str, base_url: str,
                              subcarpeta: str = "") -> list[Path]:
    """
    Detecta y descarga todos los archivos de una página.
    Los organiza en subcarpetas por tipo: pdf/, xlsx/, csv/, etc.
    """
    links = detectar_links_descarga(html, base_url)
    descargados = []

    for link in links:
        ext = link["extension"].lstrip(".")
        carpeta = config.ARCHIVOS_DIR / (subcarpeta or ext) / ext
        archivo = descargar_archivo(link["url"], carpeta)
        if archivo:
            descargados.append(archivo)
        time.sleep(0.5)

    log.info(f"Total descargados: {len(descargados)}/{len(links)}")
    return descargados


# ─── Imágenes ─────────────────────────────────────────────────────────────────

def descargar_imagen_principal(html: str, url_articulo: str,
                                portal: str, categoria: str) -> Path | None:
    """
    Descarga la imagen principal (og:image) de un artículo.
    La guarda en output/noticias/{portal}/imagenes/{categoria}/
    """
    soup = BeautifulSoup(html, "lxml")

    # Buscar og:image
    img_url = None
    for meta in soup.find_all("meta"):
        prop = meta.get("property", "") or meta.get("name", "")
        if prop in ("og:image", "twitter:image"):
            img_url = meta.get("content", "").strip()
            if img_url:
                break

    # Fallback: primera imagen grande del artículo
    if not img_url:
        for img in soup.find_all("img", src=True):
            src = img["src"]
            # Ignorar iconos y logos (generalmente pequeños o con keywords)
            if any(k in src.lower() for k in ["logo", "icon", "avatar", "pixel"]):
                continue
            if src.startswith("http"):
                img_url = src
                break

    if not img_url:
        log.debug(f"Sin imagen encontrada: {url_articulo}")
        return None

    # Completar URL relativa
    if not img_url.startswith("http"):
        img_url = urljoin(url_articulo, img_url)

    # Determinar extensión
    ext = Path(urlparse(img_url).path).suffix.lower()
    if ext not in (".jpg", ".jpeg", ".png", ".webp", ".gif"):
        ext = ".jpg"

    # Nombre basado en slug del artículo
    slug = urlparse(url_articulo).path.rstrip("/").split("/")[-1]
    slug = re.sub(r'[<>:"/\\|?*]', '_', slug)[:80]
    nombre = f"{slug}{ext}"

    carpeta = config.NOTICIAS_DIR / portal / "imagenes" / categoria
    return descargar_archivo(img_url, carpeta, nombre_custom=nombre)


def agregar_imagenes_a_noticias(portal: str, categoria: str,
                                 articulos: list[dict]) -> list[dict]:
    """
    Descarga la imagen principal de cada artículo y agrega
    la ruta local al dict del artículo bajo la clave 'imagen_local'.
    """
    log.info(f"Descargando imágenes: {portal}/{categoria} ({len(articulos)} artículos)")

    for art in articulos:
        url = art.get("url", "")
        if not url:
            art["imagen_local"] = ""
            continue

        html = acceso_simple(url)
        if not html:
            art["imagen_local"] = ""
            continue

        ruta = descargar_imagen_principal(html, url, portal, categoria)
        art["imagen_local"] = str(ruta) if ruta else ""
        time.sleep(0.3)

    return articulos


# ─── Flujo completo para una URL de datos ────────────────────────────────────

def procesar_url_datos(url: str, nombre: str,
                       forzar_playwright: bool = False) -> dict:
    """
    Flujo completo para una URL de datos:
      1. Descargar HTML
      2. Extraer tablas → guardar xlsx
      3. Detectar y descargar archivos adjuntos

    Args:
        url:    URL a procesar
        nombre: nombre base para los archivos de salida
        forzar_playwright: usar Playwright en vez de requests

    Returns:
        dict con resumen: tablas, archivos_descargados, errores
    """
    resultado = {
        "url":                  url,
        "nombre":               nombre,
        "tablas_encontradas":   0,
        "archivo_tablas":       None,
        "archivos_descargados": [],
        "error":                None,
    }

    log.info(f"Procesando URL de datos: {url}")

    html = _obtener_html(url, forzar_playwright)
    if not html:
        resultado["error"] = "No se pudo descargar el HTML"
        return resultado

    # 1. Extraer tablas
    tablas = extraer_tablas_html(html, url)
    resultado["tablas_encontradas"] = len(tablas)

    if tablas:
        archivo = guardar_tablas_xlsx(tablas, nombre, url)
        resultado["archivo_tablas"] = str(archivo) if archivo else None

    # 2. Descargar archivos adjuntos
    descargados = descargar_todos_archivos(html, url, subcarpeta=nombre)
    resultado["archivos_descargados"] = [str(p) for p in descargados]

    log.info(
        f"Resultado '{nombre}': "
        f"{len(tablas)} tablas, "
        f"{len(descargados)} archivos descargados"
    )
    return resultado


# ─── Scraping completo de un portal de datos ─────────────────────────────────

def scrapear_portal_datos(nombre: str) -> list[dict]:
    """
    Scrapea todas las URLs configuradas para un portal de datos.
    Devuelve lista de resultados por URL.
    """
    if nombre not in PORTALES_DATOS:
        log.error(f"Portal desconocido: '{nombre}'")
        return []

    cfg = PORTALES_DATOS[nombre]
    resultados = []

    log.info(f"=== Scraping datos: {nombre.upper()} ===")

    for i, url in enumerate(cfg["urls"], start=1):
        nombre_base = f"{nombre}_{i:02d}"
        r = procesar_url_datos(
            url, nombre_base,
            forzar_playwright=cfg.get("forzar_playwright", False)
        )
        resultados.append(r)
        time.sleep(config.PAUSA_ENTRE_URLS)

    return resultados