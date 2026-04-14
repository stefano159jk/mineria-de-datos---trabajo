"""
inspeccion_rpp.py — Encuentra URLs correctas de categorías RPP.
Ejecutar: python inspeccion_rpp.py
"""
from utils.navegador import acceso_simple
from bs4 import BeautifulSoup

html = acceso_simple("https://rpp.pe")
if html:
    soup = BeautifulSoup(html, "lxml")
    # Buscar links del menú principal
    links = set()
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if href.startswith("https://rpp.pe/") or href.startswith("/"):
            if href.startswith("/"):
                href = "https://rpp.pe" + href
            # Solo secciones (1-2 segmentos)
            from urllib.parse import urlparse
            segs = [s for s in urlparse(href).path.split("/") if s]
            if 1 <= len(segs) <= 2:
                links.add(href)
    for l in sorted(links):
        print(l)