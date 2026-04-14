"""
test_fase2.py — Prueba de acceso HTTP real y clasificación automática.

Ejecutar desde la carpeta scraper/:
    python test_fase2.py

Verifica:
  1. Que requests puede descargar HTML de sitios reales
  2. Que el clasificador identifica correctamente el tipo de cada página
  3. Que la detección de CAPTCHA funciona
  4. Que Playwright puede acceder a páginas con JS dinámico
"""

import time
import sys
from utils.logger import get_logger
from utils.navegador import acceso_simple, acceso_playwright, detectar_captcha
from utils.clasificador import clasificar
import config

log = get_logger("test_fase2")

# ─── URLs de prueba por tipo ──────────────────────────────────────────────────

URLS_NOTICIAS = [
    "https://www.andina.pe",
    "https://elcomercio.pe",
    "https://larepublica.pe",
]

URLS_DATOS = [
    "https://www.inei.gob.pe",
    "https://www.senamhi.gob.pe",
]

URLS_ARCHIVOS = [
    "https://www.inei.gob.pe/estadisticas/indice-tematico/poblacion-y-vivienda/",
]

TODAS = (
    [(u, "noticias") for u in URLS_NOTICIAS] +
    [(u, "datos")    for u in URLS_DATOS] +
    [(u, "archivos") for u in URLS_ARCHIVOS]
)


def probar_url_simple(url: str, tipo_esperado: str) -> dict:
    """Descarga con requests y clasifica."""
    resultado = {
        "url": url,
        "esperado": tipo_esperado,
        "obtenido": None,
        "metodo": "requests",
        "captcha": False,
        "html_len": 0,
        "ok": False,
        "nota": "",
    }

    html = acceso_simple(url)

    if html is None:
        resultado["nota"] = "Sin respuesta — prueba con Playwright"
        return resultado

    resultado["html_len"] = len(html)

    if detectar_captcha(html):
        resultado["captcha"] = True
        resultado["nota"] = "CAPTCHA detectado"
        return resultado

    tipo = clasificar(url, html)
    resultado["obtenido"] = tipo
    resultado["ok"] = (tipo == tipo_esperado)
    return resultado


def probar_url_playwright(url: str) -> dict:
    """Descarga con Playwright y clasifica."""
    resultado = {
        "url": url,
        "metodo": "playwright",
        "obtenido": None,
        "html_len": 0,
        "ok": False,
    }

    html = acceso_playwright(url)
    if html:
        resultado["html_len"] = len(html)
        resultado["obtenido"] = clasificar(url, html)
        resultado["ok"] = True

    return resultado


def imprimir_tabla(resultados: list[dict]):
    print()
    print(f"  {'URL':<45} {'ESPERADO':<12} {'OBTENIDO':<12} {'ESTADO'}")
    print("  " + "-" * 85)
    for r in resultados:
        estado = "CAPTCHA" if r.get("captcha") else ("OK" if r.get("ok") else "FAIL")
        obtenido = r.get("obtenido") or r.get("nota") or "—"
        url_corta = r["url"][:44]
        esperado = r.get("esperado", "—")
        print(f"  {url_corta:<45} {esperado:<12} {obtenido:<12} {estado}")


def main():
    log.info("=" * 65)
    log.info("FASE 2 — Prueba de acceso HTTP y clasificación")
    log.info("=" * 65)

    # ── Ronda 1: requests ──────────────────────────────────────────
    print("\n[1/2] Probando acceso con requests...")
    resultados_simple = []
    fallidos = []

    for url, tipo_esperado in TODAS:
        r = probar_url_simple(url, tipo_esperado)
        resultados_simple.append(r)
        if not r["ok"]:
            fallidos.append(url)
        time.sleep(config.PAUSA_ENTRE_URLS)

    imprimir_tabla(resultados_simple)

    # ── Ronda 2: Playwright para los que fallaron ──────────────────
    if fallidos:
        print(f"\n[2/2] Reintentando {len(fallidos)} URL(s) con Playwright...")
        resultados_pw = []
        for url in fallidos:
            r = probar_url_playwright(url)
            resultados_pw.append(r)
            time.sleep(config.PAUSA_ENTRE_URLS)

        print()
        print(f"  {'URL':<50} {'OBTENIDO':<14} {'ESTADO'}")
        print("  " + "-" * 75)
        for r in resultados_pw:
            estado = "OK" if r["ok"] else "FAIL"
            obtenido = r.get("obtenido") or "—"
            print(f"  {r['url'][:49]:<50} {obtenido:<14} {estado}")
    else:
        print("\n[2/2] Todos los sitios respondieron con requests. Playwright no necesario.")

    # ── Resumen ────────────────────────────────────────────────────
    total = len(resultados_simple)
    ok    = sum(1 for r in resultados_simple if r["ok"])
    print()
    print("=" * 65)
    print(f"  Resultado: {ok}/{total} URLs clasificadas correctamente")
    print("=" * 65)

    return 0 if ok == total else 1


if __name__ == "__main__":
    sys.exit(main())