"""
Scraper Naranja X (requests + BeautifulSoup)

Extrae tasas publicadas en un bloque HTML como:
<ul class="list unordered-list">
  <li><p class="equis-body-1"><b class="...">7 a 13 días:</b> 22% TNA</p></li>
  ...
</ul>

Salida normalizada en: `data/naranjax_rates_normalized.json` y opcional CSV
en `data/csv/naranjax_rates_normalized.csv`.

Uso:
  .\.venv\Scripts\python scrape_naranjax.py --save-csv
  (si no se pasa --url ni --html-file usa un ejemplo embebido)

"""
from pathlib import Path
import argparse
import json
import csv
import re
from datetime import datetime
from typing import Optional

import requests
from bs4 import BeautifulSoup


PAGE_USER_AGENT = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'


def parse_items_from_html(html: str):
    soup = BeautifulSoup(html, 'lxml')
    ul = soup.find('ul', class_='list')
    if ul is None:
        # intentar por clase completa
        ul = soup.find('ul', class_='unordered-list')
    results = []
    if ul:
        for li in ul.find_all('li'):
            p = li.find('p')
            if not p:
                continue
            text = p.get_text(separator=' ', strip=True)
            # Normalizar espacios
            text = re.sub(r'\s+', ' ', text)
            # Ejemplos: '7 a 13 días: 22% TNA' or '28 días: 25% TNA'
            m = re.search(r"(?P<plazo>[0-9\sa-zA-ZíÍá-]+):\s*(?P<tna>[0-9]{1,2}(?:[\.,][0-9]+)?)%\s*TNA", text, re.I)
            if m:
                plazo_raw = m.group('plazo').strip()
                tna_raw = m.group('tna').replace(',', '.')
                try:
                    tna = float(tna_raw)
                except Exception:
                    tna = None
                # intentar extraer TEA si está presente en el mismo texto
                tea = None
                mtea = re.search(r"([0-9]{1,2}(?:[\.,][0-9]+)?)%\s*TEA", text, re.I)
                if mtea:
                    try:
                        tea = float(mtea.group(1).replace(',', '.'))
                    except Exception:
                        tea = None
                results.append({'plazo': plazo_raw, 'tna': tna, 'tea': tea, 'source_snippet': text})
            else:
                # buscar pares '... 22% TNA' sin label
                m2 = re.search(r"(?P<tna>[0-9]{1,2}(?:[\.,][0-9]+)?)%\s*TNA", text, re.I)
                if m2:
                    tna = float(m2.group('tna').replace(',', '.'))
                    # intentar TEA
                    tea = None
                    mtea = re.search(r"([0-9]{1,2}(?:[\.,][0-9]+)?)%\s*TEA", text, re.I)
                    if mtea:
                        try:
                            tea = float(mtea.group(1).replace(',', '.'))
                        except Exception:
                            tea = None
                    results.append({'plazo': None, 'tna': tna, 'tea': tea, 'source_snippet': text})
    return results


def fetch_url(url: str) -> str:
    headers = {'User-Agent': PAGE_USER_AGENT, 'Accept': 'text/html'}
    r = requests.get(url, headers=headers, timeout=15)
    r.raise_for_status()
    return r.text


def run(url: Optional[str] = None, html_file: Optional[str] = None, save_csv: bool = False):
    if url:
        html = fetch_url(url)
        source_url = url
    elif html_file:
        html = Path(html_file).read_text(encoding='utf-8')
        source_url = f'file://{html_file}'
    else:
        # ejemplo embebido
        html = '''<ul class="list unordered-list"><li><p class="equis-body-1"><b class="equis-body-1-medium">7 a 13 días:</b> 22% TNA</p></li><li><p class="equis-body-1"><b class="equis-body-1-medium">14 a 27 días:</b> 22% TNA</p></li><li><p class="equis-body-1"><b class="equis-body-1-medium">28 días:</b> 25% TNA</p></li></ul>'''
        source_url = 'embedded_example'

    entries = parse_items_from_html(html)

    timestamp = datetime.now().isoformat()
    pesos = []
    for e in entries:
        plazo = e.get('plazo')
        plazo_norm = plazo if plazo else ''
        pesos.append({
            'monto': None,
            'plazo': plazo_norm,
            'tna': e.get('tna'),
            'tea': None,
            'moneda': 'PESOS',
            'importe': None,
            'intereses': None,
            'vencimiento': None,
            'source_snippet': e.get('source_snippet')
        })

    norm = {
        'timestamp': timestamp,
        'url': source_url,
        'banco': 'NARANJA X',
        'source_url': source_url,
        'currencies': {'PESOS': pesos}
    }

    p = Path('data')
    p.mkdir(parents=True, exist_ok=True)
    out_path = p / 'naranjax_rates_normalized.json'
    out_path.write_text(json.dumps(norm, indent=2, ensure_ascii=False), encoding='utf-8')
    print(f"[+] Guardado JSON normalizado en {out_path}")

    if save_csv:
        csv_dir = p / 'csv'
        csv_dir.mkdir(parents=True, exist_ok=True)
        csv_path = csv_dir / 'naranjax_rates_normalized.csv'
        with csv_path.open('w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['banco', 'timestamp', 'monto', 'plazo', 'tna', 'tea', 'moneda', 'importe', 'intereses', 'vencimiento', 'source_url'])
            for r in norm['currencies']['PESOS']:
                writer.writerow([
                    'NARANJA X',
                    timestamp,
                    r.get('monto', ''),
                    r.get('plazo', ''),
                    r.get('tna', ''),
                    r.get('tea', ''),
                    r.get('moneda', ''),
                    r.get('importe', ''),
                    r.get('intereses', ''),
                    r.get('vencimiento', ''),
                    source_url
                ])
        print(f"[+] Guardado CSV en {csv_path}")


def main():
    parser = argparse.ArgumentParser(description='Scrape Naranja X tasas desde HTML o URL and export normalized JSON/CSV')
    parser.add_argument('--url', help='URL de la página que contiene la lista de tasas')
    parser.add_argument('--html-file', help='Archivo HTML local a parsear')
    parser.add_argument('--save-csv', action='store_true', help='Guardar CSV en data/csv/')
    args = parser.parse_args()
    run(url=args.url, html_file=args.html_file, save_csv=args.save_csv)


if __name__ == '__main__':
    main()
