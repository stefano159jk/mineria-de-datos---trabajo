"""
main.py — Punto de entrada del sistema de web scraping.

Uso:
    python main.py

En la Fase 1 este archivo solo verifica que toda la infraestructura
base esté funcionando correctamente (logging, config, utils).
El pipeline completo se construye en fases posteriores.
"""

import sys
import time

import config
from utils.logger import get_logger
from utils.clasificador import clasificar
from utils.navegador import acceso_simple, detectar_captcha

log = get_logger("main")


# ─── URLs de prueba (se reemplazarán en fases posteriores) ───────────────────

URLS_PRUEBA = [
    "https://www.gob.pe/inei",
    "https://www.andina.pe/agencia/noticias-nacional.html",
    "https://www.senamhi.gob.pe/",
]


def procesar_url(url: str) -> dict:
    """
    Flujo básico para una URL:
      1. Acceso simple
      2. Detección de CAPTCHA
      3. Clasificación
    Devuelve un dict con el resultado.
    """
    resultado = {
        "url": url,
        "tipo": "desconocido",
        "captcha": False,
        "html_len": 0,
        "error": None,
    }

    log.info(f"Procesando: {url}")

    html = acceso_simple(url)
    if html is None:
        resultado["error"] = "No se pudo descargar el HTML"
        return resultado

    resultado["html_len"] = len(html)

    if detectar_captcha(html):
        resultado["captcha"] = True
        log.warning(f"CAPTCHA activo en {url} — se omite (requiere intervención manual)")
        resultado["error"] = "CAPTCHA activo"
        return resultado

    tipo = clasificar(url, html)
    resultado["tipo"] = tipo
    log.info(f"Tipo detectado: {tipo} | {url}")

    time.sleep(config.PAUSA_ENTRE_URLS)
    return resultado


def main():
    log.info("=" * 60)
    log.info("Sistema de web scraping — iniciando")
    log.info(f"Directorio de salida: {config.OUTPUT_DIR}")
    log.info("=" * 60)

    resultados = []
    for url in URLS_PRUEBA:
        r = procesar_url(url)
        resultados.append(r)

    # Resumen
    log.info("\n" + "=" * 60)
    log.info("RESUMEN DE PRUEBA — FASE 1")
    log.info("=" * 60)
    for r in resultados:
        estado = "CAPTCHA" if r["captcha"] else (r["error"] or "OK")
        log.info(f"  [{r['tipo'].upper():12}] {estado:10} | {r['url']}")
    log.info("=" * 60)

    return 0


if __name__ == "__main__":
    sys.exit(main())