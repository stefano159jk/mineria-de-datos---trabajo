"""
test_categorias.py — Prueba TODAS las categorías de los 3 portales.
Ejecutar: python test_categorias.py

Categorías: nacional, deportes, educacion, regional, salud
"""

import sys
from scrapers.noticias import scrapear_portal, guardar_noticias, PORTALES
from utils.logger import get_logger

log = get_logger("test_categorias")

PORTALES_PROBAR = ["rpp", "sinfronteras", "larepublica"]
CATEGORIAS      = ["nacional", "deportes", "educacion", "regional", "salud"]

def main():
    log.info("=" * 65)
    log.info("TEST TODAS LAS CATEGORÍAS")
    log.info("=" * 65)

    resumen = []

    for portal in PORTALES_PROBAR:
        log.info(f"\nPortal: {portal.upper()}")
        datos = scrapear_portal(portal, CATEGORIAS)
        guardar_noticias(datos, portal)

        for cat in CATEGORIAS:
            arts = datos.get(cat, [])
            resumen.append((portal, cat, len(arts)))

    # Tabla resumen
    print("\n" + "=" * 55)
    print(f"  {'Portal':<15} {'Categoría':<12} {'Arts':>5}  Estado")
    print("  " + "-" * 50)
    for portal, cat, total in resumen:
        estado = "OK" if total > 0 else "SIN DATOS"
        print(f"  {portal:<15} {cat:<12} {total:>5}  {estado}")

    print("=" * 55)
    ok    = sum(1 for _,_,t in resumen if t > 0)
    total = len(resumen)
    print(f"\n  {ok}/{total} combinaciones con datos")
    return 0

if __name__ == "__main__":
    sys.exit(main())