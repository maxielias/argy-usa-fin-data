"""
Scraper Banco Credicoop

Extrae las tablas de tasas desde
https://www.bancocredicoop.coop/personas/asalariados/ahorro-e-inversion/simulador-de-plazos-fijos

Estrategia:
- requests -> BeautifulSoup para parsear tablas HTML
- intenta detectar encabezados de tabla para columnas 'Plazo', 'TNA', 'TEA'
- asocia cada tabla con el segmento/canal buscando el encabezado previo (h1..h6) o un párrafo anterior
- guarda JSON normalizado y CSV

Opciones CLI:
  --out-json PATH    ruta para guardar JSON (default: data/credicoop_rates.json)
  --out-csv PATH     ruta para guardar CSV (default: data/csv/credicoop_rates.csv)
  --to-json-dir      también guardar JSON canónico en data/json/credicoop_rates_normalized.json
"""
import re
import json
import csv
from pathlib import Path
from datetime import datetime
import requests
from bs4 import BeautifulSoup
try:
    from playwright.sync_api import sync_playwright
except Exception:
    sync_playwright = None

URL = "https://www.bancocredicoop.coop/personas/asalariados/ahorro-e-inversion/simulador-de-plazos-fijos"


def parse_percent(s: str):
    if s is None:
        return None
    s = str(s).strip()
    if not s:
        return None
    # eliminar texto no numérico salvo , and . and -
    m = re.search(r"([0-9]+[\.,]?[0-9]*)", s)
    if not m:
        return None
    try:
        return float(m.group(1).replace(',', '.'))
    except Exception:
        return None


def find_prev_heading(el):
    # buscar elemento anterior que sea heading o strong/p/b
    for prev in el.find_all_previous(limit=10):
        if prev.name and prev.name.lower() in ['h1', 'h2', 'h3', 'h4', 'h5', 'h6']:
            return prev.get_text(strip=True)
        if prev.name and prev.name.lower() in ['p', 'strong', 'b']:
            text = prev.get_text(strip=True)
            if len(text) > 3 and any(c.isalpha() for c in text):
                return text
    return None


def parse_table(table):
    # devuelve lista de filas dict {plazo,tna,tea}
    headers = []
    rows_out = []
    thead = table.find('thead')
    if thead:
        hdr_cells = thead.find_all(['th', 'td'])
        headers = [c.get_text(strip=True).lower() for c in hdr_cells]
    else:
        # intentar primera fila como header
        first = table.find('tr')
        if first:
            headers = [c.get_text(strip=True).lower() for c in first.find_all(['th', 'td'])]

    # Normalizar índices
    idx_plazo = None
    idx_tna = None
    idx_tea = None
    for i, h in enumerate(headers):
        if 'plaz' in h or 'días' in h or 'dias' in h:
            idx_plazo = i
        if 'tna' in h:
            idx_tna = i
        if 'tea' in h:
            idx_tea = i

    # Detectar tablas pivot donde las columnas son plazos (30 días, 60 días, ...)
    prazo_col_start = None
    prazo_cols = []
    for i, h in enumerate(headers):
        # si el header contiene un número de días, considerarlo columna de plazo
        if re.search(r"\b\d{1,3}\b", h):
            if prazo_col_start is None:
                prazo_col_start = i
            prazo_cols.append(i)

    if prazo_cols:
        # interpretar la tabla como pivot: cada fila representa un segmento (ej. montos)
        # y cada columna de prazo contiene el TNA para ese segmento
        # construir plazos desde headers
        plazos = []
        for i in prazo_cols:
            plazos.append(headers[i])
        for tr in table.find_all('tr'):
            cells = [c.get_text(strip=True) for c in tr.find_all(['td', 'th'])]
            if not cells or all(not c for c in cells):
                continue
            # si la fila es header, saltar
            if headers and [x.lower() for x in cells[:len(headers)]] == headers:
                continue
            segment = cells[0] if cells else ''
            for idx, col in enumerate(prazo_cols):
                if col < len(cells):
                    cell = cells[col]
                    tna = parse_percent(cell)
                    if tna is None:
                        continue
                    plazo = plazos[idx]
                    rows_out.append({'plazo': plazo, 'tna': tna, 'tea': None, 'source_row': f"{segment} | {cell}"})
        return rows_out

    # si no detectamos TNA/TEA por header, buscaremos en cada fila por patrón
    for tr in table.find_all('tr'):
        cells = [c.get_text(strip=True) for c in tr.find_all(['td', 'th'])]
        if not cells or all(not c for c in cells):
            continue
        # si headers present y esta es la fila de header, saltar
        if headers and [x.lower() for x in cells] == headers:
            continue

        plazo = None
        tna = None
        tea = None
        if idx_plazo is not None and idx_plazo < len(cells):
            plazo = cells[idx_plazo]
        if idx_tna is not None and idx_tna < len(cells):
            tna = parse_percent(cells[idx_tna])
        if idx_tea is not None and idx_tea < len(cells):
            tea = parse_percent(cells[idx_tea])

        # heurística: si no hay tna detectado, buscar en toda la fila
        if tna is None:
            for c in cells:
                v = parse_percent(c)
                if v is not None and v > 0 and v < 200:
                    # asumir primer porcentaje es TNA
                    tna = v
                    break

        rows_out.append({'plazo': plazo, 'tna': tna, 'tea': tea, 'source_row': ' | '.join(cells)})

    return rows_out


def scrape(url=None, out_json=None, out_csv=None, to_json_dir=False):
    target = url or URL
    headers = {'User-Agent': 'Mozilla/5.0'}
    r = requests.get(target, headers=headers, timeout=20)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, 'lxml')

    tables = soup.find_all('table')
    if not tables:
        print('[!] No se encontraron tablas en la página, intentando render con Playwright...')
        if sync_playwright is None:
            print('[!] Playwright no disponible en entorno; no se pueden renderizar tablas dinámicas.')
        else:
            try:
                with sync_playwright() as pw:
                    browser = pw.chromium.launch(headless=True)
                    context = browser.new_context()
                    page = context.new_page()
                    page.goto(target, wait_until='networkidle', timeout=30000)
                    html = page.content()
                    page.close()
                    context.close()
                    browser.close()
                    soup = BeautifulSoup(html, 'lxml')
                    tables = soup.find_all('table')
                    print(f"[*] Después de renderizar con Playwright se encontraron {len(tables)} tablas")
            except Exception as e:
                print(f"[!] Playwright render falló: {e}")

    # recolectar por moneda/segmento
    data = {'timestamp': datetime.now().isoformat(), 'url': target, 'banco': 'CREDICOOP', 'source_url': target, 'currencies': {}}

    for tbl in tables:
        heading = find_prev_heading(tbl) or 'default'
        # normalizar heading para extraer moneda si aparece
        h_low = heading.lower()
        moneda = 'PESOS'
        if 'dólar' in h_low or 'dolar' in h_low or 'usd' in h_low:
            moneda = 'DOLARES'
        # parse tabla
        rows = parse_table(tbl)
        if not rows:
            continue
        if moneda not in data['currencies']:
            data['currencies'][moneda] = []
        for r in rows:
            data['currencies'][moneda].append({
                'monto': None,
                'plazo': r.get('plazo'),
                'tna': r.get('tna'),
                'tea': r.get('tea'),
                'moneda': moneda,
                'importe': None,
                'intereses': None,
                'vencimiento': None,
                'source_snippet': heading + ' | ' + r.get('source_row')
            })

    # Post-procesamiento: intentar inferir 'plazo' desde source_snippet si falta
    plazo_re = re.compile(r"(\d{1,3}\s*d[ií]as?)", re.I)
    for moneda, rows in data['currencies'].items():
        for r in rows:
            if not r.get('plazo'):
                m = plazo_re.search(r.get('source_snippet', ''))
                if m:
                    r['plazo'] = m.group(1)

    # Agregar deduplicación por plazo: conservar el primer/ mayor tna para cada plazo
    for moneda, rows in list(data['currencies'].items()):
        best = {}
        for r in rows:
            p = r.get('plazo')
            t = r.get('tna')
            if not p:
                continue
            cur = best.get(p)
            if cur is None:
                best[p] = r
                continue
            # prefer row with tna present and higher
            if (t or 0) > (cur.get('tna') or 0):
                best[p] = r
        # replace with sorted list
        data['currencies'][moneda] = [best[k] for k in sorted(best.keys(), key=lambda x: int(re.search(r"\d{1,3}", x).group(0)) if re.search(r"\d{1,3}", x) else 9999)]

    # escribir JSON y CSV
    p = Path('data')
    p.mkdir(parents=True, exist_ok=True)
    if out_json:
        outp = Path(out_json)
    else:
        outp = p / 'credicoop_rates.json'
    outp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding='utf-8')
    print(f"[+] Guardado JSON en {outp}")

    if to_json_dir:
        jdir = p / 'json'
        jdir.mkdir(parents=True, exist_ok=True)
        canon = jdir / 'credicoop_rates_normalized.json'
        canon.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding='utf-8')
        print(f"[+] Guardado JSON canónico en {canon}")

    csv_dir = p / 'csv'
    csv_dir.mkdir(parents=True, exist_ok=True)
    if out_csv:
        csvp = Path(out_csv)
    else:
        csvp = csv_dir / 'credicoop_rates.csv'

    with csvp.open('w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['banco', 'timestamp', 'moneda', 'plazo', 'tna', 'tea', 'source_snippet'])
        for moneda, rows in data['currencies'].items():
            for r in rows:
                writer.writerow(['CREDICOOP', data['timestamp'], moneda, r.get('plazo', ''), r.get('tna', ''), r.get('tea', ''), r.get('source_snippet', '')])
    print(f"[+] Guardado CSV en {csvp}")


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--url', help='URL para scrapear (por defecto la principal de credicoop)')
    parser.add_argument('--out-json', help='Ruta para JSON de salida')
    parser.add_argument('--out-csv', help='Ruta para CSV de salida')
    parser.add_argument('--to-json-dir', action='store_true', help='Guardar JSON canónico en data/json/')
    args = parser.parse_args()
    try:
        scrape(url=args.url, out_json=args.out_json, out_csv=args.out_csv, to_json_dir=args.to_json_dir)
    except Exception as e:
        print('[-] Error durante scraping:', e)
