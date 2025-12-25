"""
Scraper Banco del Sol

Flujo:
- Recupera la página https://www.bancodelsol.com/plazo-fijo/
- Busca enlace a PDF en /almacenamiento/ (texto del botón 'Ver tasas')
- Descarga PDF (usa cabeceras tipo navegador)
- Extrae texto con PyPDF2/pypdf y parsea tasas (plazo,TNA,TEA)
- Guarda JSON normalizado y CSV en `data/`

Uso:
  .\.venv\Scripts\python scrape_bancodelsol.py
  Opcional: --pdf-url para forzar URL del PDF
"""
import re
import json
import csv
from pathlib import Path
from datetime import datetime
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
try:
    from PyPDF2 import PdfReader
except Exception:
    try:
        from pypdf import PdfReader
    except Exception:
        PdfReader = None

# Playwright fallback will be imported lazily if needed
from typing import Optional


PAGE_URL = "https://www.bancodelsol.com/plazo-fijo/"
FALLBACK_PDF = "https://www.bancodelsol.com/almacenamiento/2025/12/2025.12.05_Tarifario-Web_PF.v1-1.pdf"


def fetch_pdf_url(page_url: str) -> str:
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'text/html'
    }
    resp = requests.get(page_url, headers=headers, timeout=20)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, 'lxml')
    # buscar enlace que contenga '/almacenamiento/' y termine en .pdf
    a = soup.find('a', href=re.compile(r"/almacenamiento/.+\.pdf"))
    if a:
        href = a.get('href')
        return urljoin(page_url, href)
    # fallback: buscar cualquier href con .pdf
    a2 = soup.find('a', href=re.compile(r"\.pdf"))
    if a2:
        return urljoin(page_url, a2.get('href'))
    # último recurso: usar fallback known path
    return FALLBACK_PDF


def download_pdf(url: str, dest: Path) -> None:
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'application/pdf,application/octet-stream;q=0.9,*/*;q=0.8',
        'Referer': PAGE_URL
    }
    r = requests.get(url, headers=headers, stream=True, timeout=30)
    r.raise_for_status()
    with dest.open('wb') as f:
        for chunk in r.iter_content(1024 * 32):
            if chunk:
                f.write(chunk)


def download_pdf_with_playwright(url: str, dest: Path, headless: bool = True) -> None:
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:
        raise RuntimeError('Playwright no está instalado en el entorno: ' + str(e))

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless, args=['--disable-gpu', '--no-sandbox'])
        context = browser.new_context()
        page = context.new_page()
        try:
            # 1) Try a direct request via Playwright's request API
            try:
                req_ctx = p.request.new_context()
                resp = req_ctx.get(url)
                if resp and resp.status == 200:
                    dest.write_bytes(resp.body())
                    try:
                        req_ctx.dispose()
                    except Exception:
                        pass
                    return
                try:
                    req_ctx.dispose()
                except Exception:
                    pass
            except Exception:
                pass

            # 2) Open the plazo-fijo page and trigger a browser download by clicking the PDF link
            try:
                page.goto(PAGE_URL, wait_until='networkidle', timeout=30000)
                sel = page.query_selector("a[href*='almacenamiento'][href$='.pdf']") or page.query_selector("a[href$='.pdf']")
                if sel:
                    with page.expect_download(timeout=20000) as download_info:
                        sel.click()
                    download = download_info.value
                    download.save_as(str(dest))
                    return
            except Exception:
                pass

            # 3) Try to locate href via DOM evaluation and navigate to it (which may trigger download)
            try:
                href = page.evaluate("() => { const a = Array.from(document.querySelectorAll('a')).find(x => x.href && x.href.includes('/almacenamiento/') && x.href.endsWith('.pdf')); return a ? a.href : null }")
                if href:
                    with page.expect_download(timeout=20000) as download_info:
                        page.goto(href)
                    download = download_info.value
                    download.save_as(str(dest))
                    return
            except Exception:
                pass

            # 4) Last resort: try navigating directly to the PDF with a Referer header
            try:
                context.set_extra_http_headers({'Referer': PAGE_URL})
                response2 = page.goto(url, wait_until='networkidle', timeout=30000)
                if response2 and response2.status == 200:
                    try:
                        dest.write_bytes(response2.body())
                        return
                    except Exception:
                        pass
            except Exception:
                pass

            raise RuntimeError('Playwright failed to download PDF (all strategies failed)')
        finally:
            try:
                context.close()
            except Exception:
                pass
            try:
                browser.close()
            except Exception:
                pass


def extract_text_from_pdf(path: Path) -> str:
    if PdfReader is None:
        raise RuntimeError('PyPDF2 or pypdf is required to extract text from PDF')
    reader = PdfReader(str(path))
    texts = []
    for page in reader.pages:
        try:
            t = page.extract_text() or ''
        except Exception:
            t = ''
        texts.append(t)
    return '\n'.join(texts)


def parse_rates_from_text(text: str):
    text_clean = text.replace('\r', '\n')
    # buscar triples: plazo (o rango) seguido de TNA% y opcional TEA%
    triple_re = re.compile(r"(\d{1,3}(?:\s*a\s*\d{1,3})?\s*d[ií]as?)[:\s\-]*([0-9]{1,2}[\.,]?[0-9]?)%\s*(?:TNA)?(?:[^\d%]{0,20}([0-9]{1,2}[\.,]?[0-9]?)%\s*TEA)?", re.I)
    results = []
    for m in triple_re.finditer(text_clean):
        plazo = m.group(1).strip()
        tna = float(m.group(2).replace(',', '.'))
        tea = None
        if m.group(3):
            try:
                tea = float(m.group(3).replace(',', '.'))
            except Exception:
                tea = None
        snippet_start = max(0, m.start() - 60)
        snippet_end = min(len(text_clean), m.end() + 60)
        snippet = text_clean[snippet_start:snippet_end].strip().replace('\n', ' ')
        results.append({'plazo': plazo, 'tna': tna, 'tea': tea, 'source_snippet': snippet})

    # si no encontramos con regex anterior, buscar pares 'X días: YY% TNA'
    if not results:
        pair_re = re.compile(r"(\d{1,3}(?:\s*a\s*\d{1,3})?\s*d[ií]as?)[:\s\-]*([0-9]{1,2}[\.,]?[0-9]?)%\s*TNA", re.I)
        for m in pair_re.finditer(text_clean):
            plazo = m.group(1).strip()
            tna = float(m.group(2).replace(',', '.'))
            snippet = m.group(0)
            results.append({'plazo': plazo, 'tna': tna, 'tea': None, 'source_snippet': snippet})

    # También detectar filas tipo tabla: '30 días 27.00% 30.61%'
    table_re = re.compile(r"(\d{1,3}\s*d[ií]as?)\s+([0-9]{1,2}[\.,]?[0-9]{0,2})%\s+([0-9]{1,2}[\.,]?[0-9]{0,2})%", re.I)
    for line in text_clean.splitlines():
        for m in table_re.finditer(line):
            plazo = m.group(1).strip()
            try:
                tna = float(m.group(2).replace(',', '.'))
            except Exception:
                continue
            tea = None
            try:
                tea = float(m.group(3).replace(',', '.'))
            except Exception:
                tea = None
            snippet = line.strip()
            results.append({'plazo': plazo, 'tna': tna, 'tea': tea, 'source_snippet': snippet})

    # deduplicate by plazo, prefer non-null tea and higher tna
    best = {}
    for r in results:
        p = r.get('plazo')
        cur = best.get(p)
        if cur is None:
            best[p] = r
            continue
        cur_has_tea = cur.get('tea') is not None
        r_has_tea = r.get('tea') is not None
        if r_has_tea and not cur_has_tea:
            best[p] = r
            continue
        if (r.get('tna') or 0) > (cur.get('tna') or 0):
            best[p] = r

    return sorted(best.values(), key=lambda x: x.get('plazo'))



def save_outputs(results, pdf_path: Path, pdf_url: str):
    p = Path('data')
    p.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().isoformat()
    pesos = []
    for r in results:
        pesos.append({
            'monto': None,
            'plazo': r.get('plazo'),
            'tna': r.get('tna'),
            'tea': r.get('tea'),
            'moneda': 'PESOS',
            'importe': None,
            'intereses': None,
            'vencimiento': None,
            'source_snippet': r.get('source_snippet')
        })

    out = {
        'timestamp': timestamp,
        'url': pdf_url,
        'banco': 'BANCO DEL SOL',
        'source_url': pdf_url,
        'currencies': {'PESOS': pesos}
    }

    out_path = p / 'bancodelsol_rates.json'
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding='utf-8')
    print(f"[+] Guardado JSON en {out_path}")

    csv_dir = p / 'csv'
    csv_dir.mkdir(parents=True, exist_ok=True)
    csv_path = csv_dir / 'bancodelsol_rates.csv'
    with csv_path.open('w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['banco', 'timestamp', 'plazo', 'tna', 'tea', 'moneda', 'source_snippet', 'source_pdf'])
        for r in pesos:
            writer.writerow(['BANCO DEL SOL', timestamp, r.get('plazo', ''), r.get('tna', ''), r.get('tea', ''), r.get('moneda', ''), r.get('source_snippet', ''), str(pdf_path)])
    print(f"[+] Guardado CSV en {csv_path}")


def main():
    import argparse
    parser = argparse.ArgumentParser(description='Scrape Banco del Sol rates from PDF linked on plazo-fijo page')
    parser.add_argument('--pdf-url', help='URL del PDF (omitir búsqueda en la página)')
    args = parser.parse_args()

    try:
        pdf_url = args.pdf_url if args.pdf_url else fetch_pdf_url(PAGE_URL)
        # sanitize common user typos like leading digits before the http(s)
        if pdf_url:
            idx = pdf_url.find('http')
            if idx > 0:
                pdf_url = pdf_url[idx:]
        print(f"[*] PDF URL: {pdf_url}")
    except Exception as e:
        print(f"[-] No se pudo determinar PDF URL desde la página: {e}")
        pdf_url = FALLBACK_PDF
        print(f"[*] Usando fallback: {pdf_url}")

    pdir = Path('data')
    pdir.mkdir(parents=True, exist_ok=True)
    pdf_name = Path(pdf_url).name
    pdf_path = pdir / pdf_name
    try:
        print(f"[*] Descargando PDF a {pdf_path}...")
        try:
            download_pdf(pdf_url, pdf_path)
            print(f"[*] PDF guardado en {pdf_path}")
        except Exception as e:
            print(f"[-] Descarga con requests falló: {e}\n    Intentando fallback con Playwright...")
            play_ok = False
            try:
                download_pdf_with_playwright(pdf_url, pdf_path, headless=True)
                print(f"[*] PDF descargado con Playwright en {pdf_path}")
                play_ok = True
            except Exception as e2:
                print(f"[-] Falló la descarga con Playwright: {e2}")
                play_ok = False
            if not play_ok:
                # último recurso: intentar descargar desde la URL conocida en FALLBACK_PDF
                try:
                    print(f"[*] Intentando descargar directamente desde la URL fallback conocida: {FALLBACK_PDF}")
                    download_pdf(FALLBACK_PDF, pdf_path)
                    print(f"[*] PDF guardado desde fallback en {pdf_path}")
                except Exception as e3:
                    print(f"[-] Intento de fallback directo también falló: {e3}")
                    raise
        # detectar si la descarga con requests devolvió una página HTML o archivo truncado
        size = pdf_path.stat().st_size if pdf_path.exists() else 0
        small_threshold = 5 * 1024
        need_playwright = False
        if size < small_threshold:
            need_playwright = True
        else:
            # revisar si el archivo contiene HTML (caso típico de bloqueo)
            try:
                content_start = pdf_path.read_text(encoding='utf-8', errors='ignore')[:200].lower()
                if '<!doctype html>' in content_start or '<html' in content_start:
                    need_playwright = True
            except Exception:
                # si no podemos leer como texto, asumimos binario y seguimos
                pass

        if need_playwright:
            print('[*] Descarga con requests parece bloqueada o truncada; reintentando con Playwright...')
            try:
                download_pdf_with_playwright(pdf_url, pdf_path, headless=True)
                print(f"[*] PDF descargado con Playwright en {pdf_path}")
            except Exception as e:
                print(f"[-] Falló la descarga con Playwright: {e}")
                # último intento: descargar directamente desde la URL fallback conocida
                try:
                    print(f"[*] Intentando descargar directamente desde la URL fallback conocida: {FALLBACK_PDF}")
                    download_pdf(FALLBACK_PDF, pdf_path)
                    print(f"[*] PDF guardado desde fallback en {pdf_path}")
                except Exception as e2:
                    print(f"[-] Intento de fallback directo también falló: {e2}")
        text = extract_text_from_pdf(pdf_path)
        results = parse_rates_from_text(text)
        if not results:
            print('[!] No se encontraron tasas en el PDF')
        save_outputs(results, pdf_path, pdf_url)
    except Exception as e:
        print(f"[-] Error: {e}")


if __name__ == '__main__':
    main()
