"""
test_fase3.py — Prueba del scraper de noticias.

Ejecutar desde scraper/:
    python test_fase3.py

Scrapea 1 categoría de cada portal para verificar que funciona.
Los CSVs quedan en output/noticias/{portal}/{categoria}.csv
"""

import sys
from scrapers.noticias import scrapear_y_guardar, scrapear_portal
from utils.logger import get_logger

log = get_logger("test_fase3")

# Probar solo 1 categoría por portal para ir rápido
PRUEBA = {
    "rpp":          ["nacional"],
    "sinfronteras": ["nacional"],
    "larepublica":  ["nacional"],
}


def main():
    log.info("=" * 65)
    log.info("FASE 3 — Prueba scraper de noticias")
    log.info("=" * 65)

    resumen = []

    for portal, cats in PRUEBA.items():
        log.info(f"\nPortal: {portal.upper()}")
        datos = scrapear_portal(portal, cats)

        total = sum(len(arts) for arts in datos.values())
        resumen.append((portal, cats[0], total))

        if total > 0:
            from scrapers.noticias import guardar_noticias
            carpeta = guardar_noticias(datos, portal)
            log.info(f"Guardado en: {carpeta}")

            # Mostrar preview del primer artículo
            for cat, arts in datos.items():
                if arts:
                    a = arts[0]
                    print(f"\n  Preview — {portal} / {cat}")
                    print(f"  Título:  {a['titulo'][:80]}")
                    print(f"  Fecha:   {a['fecha']}")
                    print(f"  Contenido ({len(a['contenido'])} chars): {a['contenido'][:120]}...")
                    print(f"  URL:     {a['url']}")

    # Resumen final
    print("\n" + "=" * 65)
    print("  RESUMEN FASE 3")
    print("=" * 65)
    print(f"  {'Portal':<15} {'Categoría':<12} {'Artículos'}")
    print("  " + "-" * 40)
    for portal, cat, total in resumen:
        estado = "OK" if total > 0 else "SIN DATOS"
        print(f"  {portal:<15} {cat:<12} {total:>3}   {estado}")
    print("=" * 65)

    ok = sum(1 for _, _, t in resumen if t > 0)
    print(f"\n  {ok}/{len(resumen)} portales con datos extraídos")
    return 0 if ok > 0 else 1


if __name__ == "__main__":
    sys.exit(main())