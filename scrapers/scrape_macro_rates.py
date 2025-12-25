"""
Scraper Banco Macro

Flujo:
- Opcionalmente usar --pdf-url para indicar el PDF final (por defecto intenta determinar desde la página)
- Descarga el PDF (requests, fallback Playwright)
- Extrae texto con PyPDF2/pypdf y parsea filas tipo tabla '30 días 27.00% 30.61%'
- Guarda JSON en `data/macro_rates.json` y CSV en `data/csv/macro_rates.csv`

Uso:
  .venv\Scripts\python.exe scrape_macro_rates.py --pdf-url "https://www.macro.com.ar/1517360615001"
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


PAGE_URL = "https://www.macro.com.ar/personas/inversiones/plazo-fijo"
FALLBACK_PDF = "https://www.macro.com.ar/1517360615001"


def fetch_pdf_url(page_url: str) -> str:
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'text/html'
    }
    resp = requests.get(page_url, headers=headers, timeout=20)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, 'lxml')
    a = soup.find('a', href=re.compile(r"/\d{7,}"))
    if a:
        return urljoin(page_url, a.get('href'))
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
        raise RuntimeError('Playwright no está instalado: ' + str(e))

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless, args=['--no-sandbox', '--disable-setuid-sandbox'])
        context = browser.new_context()
        page = context.new_page()
        try:
            # try direct request via request context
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
            except Exception:
                pass

            # navigate to page and click link if present
            try:
                page.goto(PAGE_URL, wait_until='networkidle', timeout=30000)
                sel = page.query_selector("a[href*='/1517']") or page.query_selector("a[target='_blank'][href$='.pdf']")
                if sel:
                    with page.expect_download(timeout=20000) as di:
                        sel.click()
                    download = di.value
                    download.save_as(str(dest))
                    return
            except Exception:
                pass

            # last resort: navigate directly
            try:
                context.set_extra_http_headers({'Referer': PAGE_URL})
                resp2 = page.goto(url, wait_until='networkidle', timeout=30000)
                if resp2 and resp2.status == 200:
                    try:
                        dest.write_bytes(resp2.body())
                        return
                    except Exception:
                        pass
            except Exception:
                pass

            raise RuntimeError('Playwright failed to download PDF')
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
        raise RuntimeError('PyPDF2/pypdf no disponible')
    reader = PdfReader(str(path))
    texts = []
    for page in reader.pages:
        try:
            texts.append(page.extract_text() or '')
        except Exception:
            texts.append('')
    return '\n'.join(texts)


def parse_rates_from_text(text: str):
    text_clean = text.replace('\r', '\n')
    results = []
    def normalize_plazo(p: str) -> str:
        # Normalize ranges and spacing: '90 - 119 días' -> '90-119 días'
        p = p.strip()
        # collapse multiple spaces
        p = re.sub(r"\s+", " ", p)
        # replace variants of dash with single hyphen
        p = re.sub(r"\s*[–—−-]\s*", "-", p)
        # replace ' - ' ranges with single '-'
        p = re.sub(r"\s*-\s*", "-", p)
        # normalize 'dias' accent and spacing
        p = p.replace(' d\u00edas', ' días') if ' d\u00edas' in p else p
        # ensure ' días' suffix when numeric
        if re.match(r"^\d+\-?\d*\s*d[ií]as?$", p, re.I):
            # force lower-case 'días'
            p = re.sub(r"d[ií]as?$", 'días', p, flags=re.I)
        return p
    # tabla tipo: '30 días 27.00% 30.61%'
    table_re = re.compile(r"(\d{1,3}(?:\s*[-–—−]\s*\d{1,3})?\s*d[ií]as?)\s+([0-9]{1,2}[\.,]?[0-9]{0,2})%\s+([0-9]{1,2}[\.,]?[0-9]{0,2})%", re.I)
    for line in text_clean.splitlines():
        for m in table_re.finditer(line):
            plazo = normalize_plazo(m.group(1))
            try:
                tna = float(m.group(2).replace(',', '.'))
            except Exception:
                continue
            tea = None
            try:
                tea = float(m.group(3).replace(',', '.'))
            except Exception:
                tea = None
            results.append({'plazo': plazo, 'tna': tna, 'tea': tea, 'source_snippet': line.strip()})

    # fallback: buscar pares 'X días: YY% TNA'
    if not results:
        pair_re = re.compile(r"(\d{1,3}(?:\s*a\s*\d{1,3})?\s*d[ií]as?)[:\s\-]*([0-9]{1,2}[\.,]?[0-9]?)%\s*TNA", re.I)
        for m in pair_re.finditer(text_clean):
            plazo = m.group(1).strip()
            tna = float(m.group(2).replace(',', '.'))
            results.append({'plazo': plazo, 'tna': tna, 'tea': None, 'source_snippet': m.group(0)})

    # dedupe
    best = {}
    for r in results:
        p = r.get('plazo')
        cur = best.get(p)
        if cur is None:
            best[p] = r
            continue
        if (r.get('tna') or 0) > (cur.get('tna') or 0):
            best[p] = r

    return sorted(best.values(), key=lambda x: x.get('plazo'))


def save_outputs(results, pdf_path: Path, pdf_url: str, out_json: str = None, out_csv: str = None, to_json_dir: bool = False):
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

    norm = {
        'timestamp': timestamp,
        'url': pdf_url,
        'banco': 'BANCO MACRO',
        'source_url': pdf_url,
        'currencies': {'PESOS': pesos}
    }

    # JSON output
    if out_json:
        out_path = Path(out_json)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(norm, indent=2, ensure_ascii=False), encoding='utf-8')
        print(f"[+] Guardado JSON en {out_path}")
    else:
        default_path = p / 'macro_rates.json'
        default_path.write_text(json.dumps(norm, indent=2, ensure_ascii=False), encoding='utf-8')
        print(f"[+] Guardado JSON en {default_path}")

    # option: also write canonical normalized JSON to data/json/
    if to_json_dir:
        json_dir = p / 'json'
        json_dir.mkdir(parents=True, exist_ok=True)
        canon = json_dir / 'macro_rates_normalized.json'
        canon.write_text(json.dumps(norm, indent=2, ensure_ascii=False), encoding='utf-8')
        print(f"[+] Guardado JSON canónico en {canon}")

    # CSV output
    csv_dir = p / 'csv'
    csv_dir.mkdir(parents=True, exist_ok=True)
    if out_csv:
        csv_path = Path(out_csv)
        csv_path.parent.mkdir(parents=True, exist_ok=True)
    else:
        csv_path = csv_dir / 'macro_rates.csv'

    with csv_path.open('w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['banco', 'timestamp', 'plazo', 'tna', 'tea', 'moneda', 'source_snippet', 'source_pdf'])
        for r in pesos:
            writer.writerow(['BANCO MACRO', timestamp, r.get('plazo', ''), r.get('tna', ''), r.get('tea', ''), r.get('moneda', ''), r.get('source_snippet', ''), str(pdf_path)])
    print(f"[+] Guardado CSV en {csv_path}")


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--pdf-url', help='URL del PDF a descargar')
    parser.add_argument('--out-json', help='Ruta para guardar JSON de salida (default: data/macro_rates.json)')
    parser.add_argument('--out-csv', help='Ruta para guardar CSV de salida (default: data/csv/macro_rates.csv)')
    parser.add_argument('--to-json-dir', action='store_true', help='También escribir JSON canónico en data/json/macro_rates_normalized.json')
    args = parser.parse_args()

    pdf_url = args.pdf_url if args.pdf_url else fetch_pdf_url(PAGE_URL)
    # sanitize
    if pdf_url:
        idx = pdf_url.find('http')
        if idx > 0:
            pdf_url = pdf_url[idx:]
    print(f"[*] PDF URL: {pdf_url}")

    pdf_name = Path(pdf_url).name
    pdf_path = Path('data') / pdf_name
    try:
        try:
            download_pdf(pdf_url, pdf_path)
        except Exception as e:
            print(f"[!] requests failed: {e}, trying Playwright fallback")
            try:
                download_pdf_with_playwright(pdf_url, pdf_path, headless=True)
            except Exception as e2:
                print(f"[!] Playwright fallback failed: {e2}, trying fallback URL")
                download_pdf(FALLBACK_PDF, pdf_path)

        print(f"[*] PDF descargado en {pdf_path}")
        text = extract_text_from_pdf(pdf_path)
        results = parse_rates_from_text(text)
        if not results:
            print('[!] No se encontraron tasas en el PDF')
        save_outputs(results, pdf_path, pdf_url, out_json=args.out_json, out_csv=args.out_csv, to_json_dir=args.to_json_dir)
    except Exception as e:
        print(f"[-] Error: {e}")


if __name__ == '__main__':
    main()
