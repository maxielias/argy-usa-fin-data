"""
Scraper Banco Nación (BNA) usando requests.

Endpoint:
  https://www.bna.com.ar/SimuladorPlazoFijo/_CalcularPlazoFijo

Payload (form-url-encoded):
  personaFisica=true&cantidadTitulares=1&capital=1000000&plazoEnDias=30

El endpoint responde HTML con una tabla. Este script hace POST para
combinaciones de `montos` y `plazos`, parsea la tabla y escribe
`data/bna_rates_normalized.json` y opcionalmente `data/csv/bna_rates_normalized.csv`.

Uso:
  .\.venv\Scripts\python scrape_bna_rates.py --save-csv

"""
import argparse
import csv
import json
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Optional, Dict

import requests
from bs4 import BeautifulSoup


API_URL = "https://www.bna.com.ar/SimuladorPlazoFijo/_CalcularPlazoFijo"


def parse_money(s: Optional[str]) -> Optional[float]:
    if s is None:
        return None
    if isinstance(s, (int, float)):
        return float(s)
    t = str(s).strip()
    if not t:
        return None
    # eliminar símbolos y espacios
    cleaned = re.sub(r"[^0-9,.-]", "", t)
    if not cleaned:
        return None
    try:
        # reemplazar miles '.' por nada y decimales ',' por '.' si corresponde
        if cleaned.count(',') == 1 and cleaned.count('.') >= 1:
            # formato ambiguo, prefer eliminar miles
            cleaned = cleaned.replace('.', '')
        cleaned = cleaned.replace('.', '').replace(',', '.')
        return float(cleaned)
    except Exception:
        try:
            return float(cleaned)
        except Exception:
            return None


def parse_tna(s: Optional[str]) -> Optional[float]:
    if s is None:
        return None
    if isinstance(s, (int, float)):
        return float(s)
    t = str(s).strip()
    if not t:
        return None
    cleaned = t.replace('%', '').replace(',', '.').strip()
    try:
        return float(cleaned)
    except Exception:
        # extraer números
        m = re.search(r"([0-9]+[\.,]?[0-9]*)", cleaned)
        if m:
            try:
                return float(m.group(1).replace(',', '.'))
            except Exception:
                return None
        return None


def post_simulate(capital: int, plazo: int) -> str:
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8'
    }
    data = {
        'personaFisica': 'true',
        'cantidadTitulares': '1',
        'capital': str(capital),
        'plazoEnDias': str(plazo)
    }
    resp = requests.post(API_URL, data=data, headers=headers, timeout=20)
    resp.raise_for_status()
    return resp.text


def parse_table(html: str) -> Dict[str, Dict[str, str]]:
    """Parsea la tabla de respuesta y devuelve dict[channel][label] = value
    Por ejemplo: {'Sucursal': {'Plazo': '30 días', 'Capital':'$1.000.000', ...}, 'Electrónico': {...}}
    """
    soup = BeautifulSoup(html, 'lxml')
    table = soup.find('table', class_='table')
    if not table:
        raise RuntimeError('No se encontró la tabla en la respuesta HTML')

    # obtener nombres de columnas desde thead (ej: ['Canal','Sucursal','Electrónico'])
    headers = []
    thead = table.find('thead')
    if thead:
        ths = thead.find_all('th')
        headers = [th.get_text(strip=True) for th in ths]
    # canales son las columnas excepto la primera
    channels = headers[1:] if headers and len(headers) > 1 else []
    if not channels:
        # fallback: asumir dos canales comunes
        channels = ['Sucursal', 'Electrónico']

    result: Dict[str, Dict[str, str]] = {ch: {} for ch in channels}

    tbody = table.find('tbody')
    rows = tbody.find_all('tr') if tbody else []
    for tr in rows:
        cols = [td.get_text(separator=' ', strip=True) for td in tr.find_all(['td', 'th'])]
        if not cols:
            continue
        label = cols[0]
        for idx, ch in enumerate(channels):
            val = cols[idx + 1] if idx + 1 < len(cols) else ''
            result[ch][label] = val

    return result


def run(montos: Optional[List[int]] = None, plazos: Optional[List[int]] = None, save_csv: bool = False):
    if montos is None:
        montos = list(range(1_000_000, 11_000_000, 1_000_000))
    if plazos is None:
        plazos = [30, 60, 90, 180]

    timestamp = datetime.now().isoformat()
    entries = []

    for plazo in plazos:
        for monto in montos:
            try:
                print(f"[*] POST BNA plazo={plazo} capital={monto}...")
                html = post_simulate(monto, plazo)
                parsed = parse_table(html)
                # por cada canal, armar registro
                for channel, data in parsed.items():
                    plazo_raw = data.get('Plazo') or data.get('plazo') or f"{plazo} días"
                    # extraer número de días
                    m = re.search(r"(\d+)", str(plazo_raw))
                    plazo_days = int(m.group(1)) if m else plazo

                    capital = parse_money(data.get('Capital') or data.get('capital') or str(monto))
                    intereses = parse_money(data.get('Intereses ganados') or data.get('Intereses') or data.get('intereses ganados'))
                    importe = parse_money(data.get('Monto total') or data.get('Monto') or data.get('monto total'))
                    tna = parse_tna(data.get('TNA') or data.get('tna'))
                    tea = parse_tna(data.get('TEA') or data.get('tea'))

                    venc = (datetime.now() + timedelta(days=plazo_days)).strftime('%d/%m/%Y')

                    entry = {
                        'monto': capital,
                        'plazo': f"{plazo_days} días",
                        'tna': tna,
                        'tea': tea,
                        'moneda': 'PESOS',
                        'importe': importe,
                        'intereses': intereses,
                        'vencimiento': venc,
                        'channel': channel
                    }
                    entries.append(entry)
            except Exception as e:
                print(f"[-] Error BNA plazo={plazo} monto={monto}: {e}")

    # Escribir JSON normalizado
    p = Path('data')
    p.mkdir(parents=True, exist_ok=True)
    norm = {
        'timestamp': timestamp,
        'url': API_URL,
        'banco': 'BNA',
        'source_url': API_URL,
        'currencies': {'PESOS': entries}
    }
    out_path = p / 'bna_rates_normalized.json'
    out_path.write_text(json.dumps(norm, indent=2, ensure_ascii=False), encoding='utf-8')
    print(f"[+] Guardado JSON normalizado en {out_path}")

    # CSV
    if save_csv:
        csv_dir = p / 'csv'
        csv_dir.mkdir(parents=True, exist_ok=True)
        csv_path = csv_dir / 'bna_rates_normalized.csv'
        with csv_path.open('w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['banco', 'timestamp', 'monto', 'plazo', 'tna', 'tea', 'moneda', 'importe', 'intereses', 'vencimiento', 'channel', 'source_url'])
            for row in norm['currencies']['PESOS']:
                writer.writerow([
                    'BNA',
                    timestamp,
                    row.get('monto', ''),
                    row.get('plazo', ''),
                    row.get('tna', ''),
                    row.get('tea', ''),
                    row.get('moneda', ''),
                    row.get('importe', ''),
                    row.get('intereses', ''),
                    row.get('vencimiento', ''),
                    row.get('channel', ''),
                    API_URL
                ])
        print(f"[+] Guardado CSV en {csv_path}")


def main():
    parser = argparse.ArgumentParser(description='Scrape BNA plazo fijo simulator and export normalized JSON/CSV')
    parser.add_argument('--save-csv', action='store_true', help='Guardar también CSV en data/csv/')
    parser.add_argument('--montos', nargs='*', type=int, help='Lista de montos a simular (ej: --montos 1000000 2000000)')
    parser.add_argument('--plazos', nargs='*', type=int, help='Lista de plazos en días (ej: --plazos 30 60 90)')
    args = parser.parse_args()
    montos = args.montos if args.montos else None
    plazos = args.plazos if args.plazos else None
    run(montos=montos, plazos=plazos, save_csv=args.save_csv)


if __name__ == '__main__':
    main()
