"""
inspeccion5.py — Inspecciona Diario Sin Fronteras.
Ejecutar: python inspeccion5.py
"""
from utils.navegador import acceso_simple
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse

def inspeccionar_listado(url):
    print(f"\nURL: {url}")
    html = acceso_simple(url)
    if not html:
        print("  SIN RESPUESTA")
        return []

    soup = BeautifulSoup(html, "lxml")
    base = "{0.scheme}://{0.netloc}".format(urlparse(url))

    # Links tipo artículo
    links = []
    vistos = set()
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if href.startswith("/"):
            href = base + href
        if href in vistos or not href.startswith(base):
            continue
        path = urlparse(href).path
        segs = [s for s in path.split("/") if s]
        if len(segs) >= 2 and path.count("-") >= 2:
            links.append(href)
            vistos.add(href)

    print(f"  Links artículo: {len(links)}")
    for l in links[:5]:
        print(f"    {l}")

    # Contenedores
    kws = ['card','item','story','article','news','nota','post','entry']
    encontrados = {}
    for tag in soup.find_all(['div','li','article'], class_=True):
        clase = ' '.join(tag.get('class',[]))
        for kw in kws:
            if kw in clase.lower():
                encontrados[clase] = encontrados.get(clase,0) + 1
    print("  Contenedores:")
    for clase, c in sorted(encontrados.items(), key=lambda x:-x[1])[:5]:
        print(f"    [{c:2}x] {clase[:70]}")

    return links

def inspeccionar_articulo(url):
    print(f"\nArtículo: {url}")
    html = acceso_simple(url)
    if not html:
        print("  SIN RESPUESTA")
        return
    soup = BeautifulSoup(html, "lxml")

    for sel in ["h1","h1.title","h1.entry-title"]:
        t = soup.select_one(sel)
        if t and t.get_text(strip=True):
            print(f"  Título [{sel}]: {t.get_text(strip=True)[:80]}")
            break

    for sel in ["time","span.date","span.fecha","div.date","span.published"]:
        t = soup.select_one(sel)
        if t:
            print(f"  Fecha  [{sel}]: {t.get('datetime', t.get_text(strip=True))[:40]}")
            break

    mejores = []
    for sel in ["article p","div.entry-content p","div.post-content p",
                "div.content p","div.td-post-content p","div.single-content p",
                "div[class*='content'] p","div[class*='post'] p","main p"]:
        tags = soup.select(sel)
        ps = [t.get_text(strip=True) for t in tags if len(t.get_text(strip=True)) > 40]
        if ps:
            mejores.append((sel, len(ps), ps[0][:80]))
    if mejores:
        mejores.sort(key=lambda x: -x[1])
        print(f"  Cuerpo [{mejores[0][0]}] ({mejores[0][1]}p): {mejores[0][2]}...")
    else:
        print("  Cuerpo: no encontrado — buscando divs con párrafos...")
        for div in soup.find_all(["div","section","article"], class_=True):
            ps = [p.get_text(strip=True) for p in div.find_all("p")
                  if len(p.get_text(strip=True)) > 40]
            if len(ps) >= 2:
                clase = " ".join(div.get("class",""))[:60]
                print(f"    [{len(ps)}p] .{clase} → {ps[0][:70]}")

print("="*60)
print("DIARIO SIN FRONTERAS")
print("="*60)

# Probar URLs de secciones
urls_secciones = [
    "https://diariosinfronteras.com.pe",
    "https://diariosinfronteras.com.pe/category/nacional/",
    "https://diariosinfronteras.com.pe/category/politica/",
    "https://diariosinfronteras.com.pe/category/deportes/",
    "https://diariosinfronteras.com.pe/noticias/",
]

links_encontrados = []
for url in urls_secciones:
    links = inspeccionar_listado(url)
    if links:
        links_encontrados = links
        break

if links_encontrados:
    inspeccionar_articulo(links_encontrados[0])