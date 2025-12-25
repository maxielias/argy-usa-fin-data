"""
Scraper Santander usando Playwright para sortear protecciones y descargar el PDF.
- Abre la página como navegador real
- Extrae el `href` del `<a id="btnEdit">` o busca el enlace alternativo
- Navega al PDF y obtiene su contenido (response.body())
- Guarda PDF en `data/` y reutiliza funciones de `scrape_santander_rates.py` para extraer y guardar resultados
"""
from pathlib import Path
from urllib.parse import urljoin
from datetime import datetime

from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup

# Reutilizamos las funciones de parsing ya definidas
from scrape_santander_rates import parse_rates_from_text, save_outputs

BASE = "https://www.santander.com.ar"
PAGE_URL = "https://www.santander.com.ar/personas/inversiones/super-plazo-fijo"


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(user_agent=("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                                              "AppleWebKit/537.36 (KHTML, like Gecko) "
                                              "Chrome/120.0.0.0 Safari/537.36"))
        page = ctx.new_page()
        print("[*] Solicitando HTML de la página vía page.request.get()...")
        headers = {
            "User-Agent": ctx._options.get('userAgent') if hasattr(ctx, '_options') else "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "es-AR,es;q=0.9,en;q=0.8",
            "Referer": BASE,
        }
        resp = page.request.get(PAGE_URL, headers=headers, timeout=60000)
        if not resp.ok:
            browser.close()
            raise RuntimeError(f"No se pudo obtener la página, status={resp.status}")
        html = resp.text()
        soup = BeautifulSoup(html, "lxml")
        # buscar el enlace en el HTML
        a = soup.find("a", id="btnEdit")
        if not a:
            a = soup.find("a", href=re.compile(r"Grilla_tasas_"))
        if not a:
            browser.close()
            raise RuntimeError("No se encontró el enlace al PDF (desde request)")
        href = a.get("href")
        pdf_url = urljoin(BASE, href)
        print(f"[*] PDF URL detectada: {pdf_url}")

        # Descargar el PDF usando la API de request del browser (con cookies/headers del contexto)
        print("[*] Descargando PDF via page.request.get()...")
        pdf_resp = page.request.get(pdf_url, headers=headers, timeout=60000)
        if not pdf_resp.ok:
            browser.close()
            raise RuntimeError(f"No se pudo descargar PDF, status={pdf_resp.status}")
        content = pdf_resp.body()
        pdir = Path('data')
        pdir.mkdir(parents=True, exist_ok=True)
        pdf_name = Path(pdf_url).name
        pdf_path = pdir / pdf_name
        with pdf_path.open('wb') as f:
            f.write(content)
        print(f"[*] PDF guardado en {pdf_path}")

        # Extraer texto usando funciones existentes
        print("[*] Extrayendo texto y parseando tasas...")
        # leer contenido con las utilidades del otro script: parse_rates_from_text acepta texto
        from scrape_santander_rates import extract_text_from_pdf
        text = extract_text_from_pdf(pdf_path)
        results = parse_rates_from_text(text)

        # Guardar outputs usando función existente
        save_outputs(results, text, pdf_path)

        browser.close()


if __name__ == '__main__':
    main()
