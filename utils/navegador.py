"""
utils/navegador.py — Abstracción de acceso HTTP.

Provee dos estrategias:
  • acceso_simple()    → requests (páginas estáticas)
  • acceso_playwright() → Playwright (JS dinámico, Cloudflare, etc.)

Ambas devuelven el HTML como string o None si fallan.
"""

import time
import requests
from bs4 import BeautifulSoup

import config
from utils.logger import get_logger

log = get_logger(__name__)


# ─── Acceso simple (requests) ─────────────────────────────────────────────────

def acceso_simple(url: str) -> str | None:
    """
    Descarga el HTML de una URL usando requests.
    Aplica reintentos automáticos según config.MAX_REINTENTOS.
    Devuelve el HTML como string, o None si todos los intentos fallan.
    """
    for intento in range(1, config.MAX_REINTENTOS + 1):
        try:
            log.debug(f"[requests] intento {intento}/{config.MAX_REINTENTOS} → {url}")
            resp = requests.get(
                url,
                headers=config.HEADERS,
                timeout=config.REQUEST_TIMEOUT,
                allow_redirects=True,
            )
            resp.raise_for_status()
            resp.encoding = resp.apparent_encoding or "utf-8"
            log.info(f"[requests] OK ({resp.status_code}) → {url}")
            return resp.text

        except requests.exceptions.HTTPError as e:
            log.warning(f"[requests] HTTP {e.response.status_code} en {url}")
            if e.response.status_code in (403, 429):
                log.warning("Posible bloqueo o rate-limit. Considera usar Playwright.")
            break  # no reintentar errores 4xx/5xx definitivos

        except requests.exceptions.ConnectionError:
            log.warning(f"[requests] Sin conexión ({intento}/{config.MAX_REINTENTOS}) → {url}")

        except requests.exceptions.Timeout:
            log.warning(f"[requests] Timeout ({intento}/{config.MAX_REINTENTOS}) → {url}")

        except Exception as e:
            log.error(f"[requests] Error inesperado: {e}", exc_info=True)
            break

        if intento < config.MAX_REINTENTOS:
            time.sleep(config.PAUSA_REINTENTOS)

    log.error(f"[requests] Todos los intentos fallaron → {url}")
    return None


# ─── Acceso con Playwright ────────────────────────────────────────────────────

def acceso_playwright(url: str, esperar_selector: str | None = None) -> str | None:
    """
    Descarga el HTML usando Playwright (Chromium headless).
    Útil para:
      - Páginas con JavaScript pesado
      - Protecciones tipo Cloudflare Turnstile (CAPTCHA pasivo)
      - Contenido que carga después de scroll/click

    Args:
        url:              URL a visitar
        esperar_selector: CSS selector opcional; espera a que ese elemento
                          aparezca antes de capturar el HTML (ej. "table.datos")

    Devuelve el HTML como string, o None si falla.
    """
    try:
        from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout
    except ImportError:
        log.error("Playwright no está instalado. Ejecuta: pip install playwright && playwright install chromium")
        return None

    log.debug(f"[playwright] iniciando → {url}")
    html = None

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=config.PLAYWRIGHT_HEADLESS,
                slow_mo=config.PLAYWRIGHT_SLOWMO,
            )
            context = browser.new_context(
                user_agent=config.HEADERS["User-Agent"],
                locale="es-PE",
                viewport={"width": 1280, "height": 800},
            )
            page = context.new_page()

            # Bloquear recursos innecesarios (imágenes, fuentes) → más rápido
            page.route("**/*.{png,jpg,jpeg,gif,webp,svg,woff,woff2,ttf}", lambda r: r.abort())

            page.goto(url, timeout=config.PLAYWRIGHT_TIMEOUT, wait_until="domcontentloaded")

            if esperar_selector:
                try:
                    page.wait_for_selector(esperar_selector, timeout=config.PLAYWRIGHT_TIMEOUT)
                    log.debug(f"[playwright] selector '{esperar_selector}' encontrado")
                except PWTimeout:
                    log.warning(f"[playwright] timeout esperando selector '{esperar_selector}'")

            # Scroll suave para simular usuario y disparar lazy-load
            page.evaluate("window.scrollTo(0, document.body.scrollHeight / 2)")
            time.sleep(0.8)

            html = page.content()
            log.info(f"[playwright] OK → {url}")

            browser.close()

    except Exception as e:
        log.error(f"[playwright] Error: {e}", exc_info=True)

    return html


# ─── Detección de CAPTCHA activo ──────────────────────────────────────────────

def detectar_captcha(html: str) -> bool:
    """
    Heurística simple para detectar CAPTCHAs activos en el HTML recibido.
    Si devuelve True, la URL requiere intervención manual.
    """
    if not html:
        return False
    indicadores = [
        "recaptcha",
        "hcaptcha",
        "cf-challenge",       # Cloudflare challenge page
        "please verify you are a human",
        "verifica que eres humano",
        "captcha",
    ]
    html_lower = html.lower()
    for ind in indicadores:
        if ind in html_lower:
            log.warning(f"CAPTCHA activo detectado (indicador: '{ind}')")
            return True
    return False


# ─── Helper: HTML → BeautifulSoup ────────────────────────────────────────────

def parsear(html: str) -> BeautifulSoup:
    """Convierte un string HTML en un objeto BeautifulSoup listo para parsear."""
    return BeautifulSoup(html, "lxml")