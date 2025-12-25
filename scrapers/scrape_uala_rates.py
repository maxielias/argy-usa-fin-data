"""
Scraper Ualá (requests)

Extrae tasas TNA/TEA embebidas en el HTML de la landing
https://www.uala.com.ar/inversiones/plazo-fijo

Busca patrones como:
  "TNA 30 días: 27,00%|TNA 60 días: 30,00%|...|TEA 30 días: 30,61%|..."

Genera `data/uala_rates_normalized.json` y opcional CSV.
"""
import re
import json
import csv
from pathlib import Path
from datetime import datetime
from typing import Dict

import requests

PAGE_URL = "https://www.uala.com.ar/inversiones/plazo-fijo"


def fetch_page_text(url: str) -> str:
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }
    r = requests.get(url, headers=headers, timeout=20)
    r.raise_for_status()
    return r.text


def parse_tnas_and_teas(text: str) -> Dict[int, Dict[str, float]]:
    # Buscar la porción donde vienen las TNA/TEA en cadena
    # Ejemplo: "TNA 30 días: 27,00%|TNA 60 días: 30,00%|...|TEA 30 días: 30,61%|..."
    found = {}

    # Buscar todas las ocurrencias de 'TNA <n> días: <num>%'
    for m in re.finditer(r"TNA\s*(\d{1,3})\s*d[ií]as:\s*([0-9\.,]+)%", text, flags=re.IGNORECASE):
        plazo = int(m.group(1))
        tna = float(m.group(2).replace('.', '').replace(',', '.')) if m.group(2) else None
        if plazo not in found:
            found[plazo] = {}
        found[plazo]['tna'] = tna

    # Buscar TEA
    for m in re.finditer(r"TEA\s*(\d{1,3})\s*d[ií]as:\s*([0-9\.,]+)%", text, flags=re.IGNORECASE):
        plazo = int(m.group(1))
        tea = float(m.group(2).replace('.', '').replace(',', '.')) if m.group(2) else None
        if plazo not in found:
            found[plazo] = {}
        found[plazo]['tea'] = tea

    return found


def run(save_csv: bool = False):
    text = fetch_page_text(PAGE_URL)
    rates_map = parse_tnas_and_teas(text)
    timestamp = datetime.now().isoformat()

    entries = []
    for plazo, vals in sorted(rates_map.items()):
        entries.append({
            'monto': None,
            'plazo': f"{plazo} días",
            'tna': vals.get('tna'),
            'tea': vals.get('tea'),
            'moneda': 'PESOS',
            'importe': None,
            'intereses': None,
            'vencimiento': None,
            'source_snippet': f"TNA {plazo}d: {vals.get('tna')} TEA: {vals.get('tea')}"
        })

    p = Path('data')
    p.mkdir(parents=True, exist_ok=True)
    norm = {
        'timestamp': timestamp,
        'url': PAGE_URL,
        'banco': 'UALA',
        'source_url': PAGE_URL,
        'currencies': {'PESOS': entries}
    }
    out_path = p / 'uala_rates_normalized.json'
    out_path.write_text(json.dumps(norm, indent=2, ensure_ascii=False), encoding='utf-8')
    print(f"[+] Guardado JSON normalizado en {out_path}")

    if save_csv:
        csv_dir = p / 'csv'
        csv_dir.mkdir(parents=True, exist_ok=True)
        csv_path = csv_dir / 'uala_rates_normalized.csv'
        with csv_path.open('w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['banco', 'timestamp', 'monto', 'plazo', 'tna', 'tea', 'moneda', 'importe', 'intereses', 'vencimiento', 'source_url'])
            for r in norm['currencies']['PESOS']:
                writer.writerow([
                    'UALA',
                    timestamp,
                    r.get('monto', ''),
                    r.get('plazo', ''),
                    r.get('tna', ''),
                    r.get('tea', ''),
                    r.get('moneda', ''),
                    r.get('importe', ''),
                    r.get('intereses', ''),
                    r.get('vencimiento', ''),
                    PAGE_URL
                ])
        print(f"[+] Guardado CSV en {csv_path}")


def main():
    import argparse
    parser = argparse.ArgumentParser(description='Scrape Ualá landing for TNA/TEA and export normalized JSON/CSV')
    parser.add_argument('--save-csv', action='store_true', help='Guardar también CSV en data/csv/')
    args = parser.parse_args()
    run(save_csv=args.save_csv)


if __name__ == '__main__':
    main()
