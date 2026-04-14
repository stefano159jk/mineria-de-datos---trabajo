"""
config.py — Configuración central del sistema de scraping.
Todas las constantes, rutas y parámetros ajustables están aquí.
"""

from pathlib import Path

# ─── Rutas base ──────────────────────────────────────────────────────────────

BASE_DIR    = Path(__file__).parent
OUTPUT_DIR  = BASE_DIR / "output"
DATOS_DIR   = OUTPUT_DIR / "datos"
NOTICIAS_DIR = OUTPUT_DIR / "noticias"
ARCHIVOS_DIR = OUTPUT_DIR / "archivos"
LOGS_DIR    = BASE_DIR / "logs"

# Crear directorios si no existen
for _dir in (DATOS_DIR, NOTICIAS_DIR, ARCHIVOS_DIR, LOGS_DIR):
    _dir.mkdir(parents=True, exist_ok=True)

# ─── HTTP / Requests ─────────────────────────────────────────────────────────

REQUEST_TIMEOUT  = 20          # segundos
MAX_REINTENTOS   = 3           # veces que se reintenta una URL fallida
PAUSA_REINTENTOS = 3           # segundos entre reintentos
PAUSA_ENTRE_URLS = 1.5         # segundos de cortesía entre requests

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "es-PE,es;q=0.9,en;q=0.8",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

# ─── Playwright ──────────────────────────────────────────────────────────────

PLAYWRIGHT_TIMEOUT   = 30_000  # ms (30 s)
PLAYWRIGHT_HEADLESS  = True    # False para ver el navegador abrirse
PLAYWRIGHT_SLOWMO    = 50      # ms entre acciones (simula usuario humano)

# ─── Clasificador de contenido ───────────────────────────────────────────────

# Palabras clave en la URL que sugieren cada tipo
KEYWORDS_NOTICIAS = [
    "noticias", "news", "noticia", "articulo", "article",
    "prensa", "periodico", "diario", "blog", "post",
]

KEYWORDS_DATOS = [
    "estadistica", "estadísticas", "datos", "data", "inei",
    "reporte", "informe", "censo", "ine", "senamhi", "meteorolog",
]

KEYWORDS_ARCHIVOS = [
    ".xlsx", ".xls", ".pdf", ".csv", ".zip", ".rar",
    "descarga", "download", "descargar",
]

# ─── Categorías de noticias ──────────────────────────────────────────────────

CATEGORIAS_NOTICIAS = [
    "nacional",
    "deportes",
    "educacion",
    "regional",
    "salud",
]

# ─── Logging ─────────────────────────────────────────────────────────────────

LOG_FILE   = LOGS_DIR / "scraper.log"
LOG_LEVEL  = "INFO"   # DEBUG | INFO | WARNING | ERROR

# ─── Formatos de salida ───────────────────────────────────────────────────────

ENCODING_CSV = "utf-8-sig"   # compatible con Excel en español