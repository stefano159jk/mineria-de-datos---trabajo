"""
test_fase4.py — Prueba del scraper de datos, archivos e imágenes.
Ejecutar: python test_fase4.py

Verifica:
  1. Extracción de tablas HTML → xlsx
  2. Descarga de archivos (PDF, Excel)
  3. Descarga de imagen principal de noticias
"""

import sys
from scrapers.datos import (
    procesar_url_datos,
    descargar_imagen_principal,
    detectar_links_descarga,
)
from scrapers.noticias import scrapear_portal
from utils.navegador import acceso_simple
from utils.logger import get_logger

log = get_logger("test_fase4")

# URLs de datos a probar
URLS_DATOS = [
    {
        "nombre": "inei_poblacion",
        "url": "https://www.inei.gob.pe/estadisticas/indice-tematico/poblacion-y-vivienda/",
        "playwright": True,
    },
    {
        "nombre": "senamhi_lima",
        "url": "https://www.senamhi.gob.pe/main.php?dp=lima&p=pronostico-detalle-localidad",
        "playwright": False,
    },
    {
        "nombre": "inei_economia",
        "url": "https://www.inei.gob.pe/estadisticas/indice-tematico/economia/",
        "playwright": True,
    },
]


def probar_datos():
    print("\n" + "="*60)
    print("  TEST 1 — Extracción de tablas y descarga de archivos")
    print("="*60)

    resultados = []
    for cfg in URLS_DATOS:
        log.info(f"Procesando: {cfg['nombre']}")
        r = procesar_url_datos(cfg["url"], cfg["nombre"], cfg["playwright"])
        resultados.append(r)

    print(f"\n  {'Nombre':<20} {'Tablas':>7} {'Archivos':>9}  Estado")
    print("  " + "-"*50)
    for r in resultados:
        estado = "ERROR" if r["error"] else "OK"
        print(f"  {r['nombre']:<20} {r['tablas_encontradas']:>7} "
              f"{len(r['archivos_descargados']):>9}  {estado}")
        if r["archivo_tablas"]:
            print(f"    → Tablas: {r['archivo_tablas']}")
        for arch in r["archivos_descargados"][:2]:
            print(f"    → Archivo: {arch}")


def probar_imagenes():
    print("\n" + "="*60)
    print("  TEST 2 — Descarga de imagen principal de noticias")
    print("="*60)

    # Scrapear 2 artículos de RPP para probar imágenes
    log.info("Obteniendo artículos de RPP para probar imágenes...")
    datos = scrapear_portal("rpp", ["nacional"])
    articulos = datos.get("nacional", [])[:2]

    if not articulos:
        print("  Sin artículos para probar")
        return

    print(f"\n  Probando con {len(articulos)} artículos de RPP/nacional")
    for art in articulos:
        url = art["url"]
        html = acceso_simple(url)
        if not html:
            print(f"  FAIL (sin HTML): {url[:60]}")
            continue

        ruta = descargar_imagen_principal(html, url, "rpp", "nacional")
        if ruta and ruta.exists():
            kb = ruta.stat().st_size // 1024
            print(f"  OK  [{kb:4} KB] {ruta.name}")
            print(f"       URL: {url[:70]}")
        else:
            print(f"  SIN IMAGEN: {url[:70]}")


def probar_deteccion_links():
    print("\n" + "="*60)
    print("  TEST 3 — Detección de links de descarga")
    print("="*60)

    # Usar una página con descargas conocidas
    urls_con_descargas = [
        "https://www.inei.gob.pe/estadisticas/indice-tematico/poblacion-y-vivienda/",
        "https://www.gob.pe/inei",
    ]

    for url in urls_con_descargas:
        html = acceso_simple(url)
        if not html:
            # Intentar con playwright
            from utils.navegador import acceso_playwright
            html = acceso_playwright(url)
        if not html:
            print(f"  FAIL: {url}")
            continue

        links = detectar_links_descarga(html, url)
        print(f"\n  {url[:60]}")
        print(f"  Links de descarga encontrados: {len(links)}")
        for l in links[:4]:
            print(f"    [{l['extension']}] {l['nombre'][:50]}")
            print(f"         {l['url'][:70]}")


def main():
    log.info("="*60)
    log.info("FASE 4 — Scraper de datos, archivos e imágenes")
    log.info("="*60)

    probar_datos()
    probar_imagenes()
    probar_deteccion_links()

    print("\n" + "="*60)
    print("  Fase 4 completada")
    print("  Revisa output/datos/     → tablas xlsx")
    print("  Revisa output/archivos/  → pdf, xlsx descargados")
    print("  Revisa output/noticias/rpp/imagenes/ → imágenes")
    print("="*60)
    return 0


if __name__ == "__main__":
    sys.exit(main())