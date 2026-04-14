"""
utils/logger.py — Logger centralizado para todo el sistema.

Uso:
    from utils.logger import get_logger
    log = get_logger(__name__)
    log.info("Mensaje")
    log.error("Error", exc_info=True)
"""

import logging
import sys
from pathlib import Path

# Importamos solo lo necesario de config para evitar imports circulares
_LOG_FILE  = Path(__file__).parent.parent / "logs" / "scraper.log"
_LOG_LEVEL = logging.INFO

_FORMATO = "%(asctime)s | %(levelname)-8s | %(name)-25s | %(message)s"
_FECHA   = "%Y-%m-%d %H:%M:%S"

_inicializado = False


def _inicializar():
    global _inicializado
    if _inicializado:
        return

    root = logging.getLogger()
    root.setLevel(_LOG_LEVEL)

    # Handler consola (stdout)
    h_consola = logging.StreamHandler(sys.stdout)
    h_consola.setLevel(_LOG_LEVEL)
    h_consola.setFormatter(logging.Formatter(_FORMATO, datefmt=_FECHA))

    # Handler archivo (rotación manual: un archivo por ejecución)
    _LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    h_archivo = logging.FileHandler(_LOG_FILE, encoding="utf-8")
    h_archivo.setLevel(logging.DEBUG)   # el archivo guarda TODO
    h_archivo.setFormatter(logging.Formatter(_FORMATO, datefmt=_FECHA))

    root.addHandler(h_consola)
    root.addHandler(h_archivo)

    # Silenciar librerías muy verbosas
    for lib in ("urllib3", "charset_normalizer", "playwright"):
        logging.getLogger(lib).setLevel(logging.WARNING)

    _inicializado = True


def get_logger(nombre: str) -> logging.Logger:
    """Devuelve un logger listo para usar. Llámalo al inicio de cada módulo."""
    _inicializar()
    return logging.getLogger(nombre)