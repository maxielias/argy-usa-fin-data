"""
Scraper Banco Galicia (versión API usando requests).

Este script usa el endpoint:
  https://www.galicia.ar/services/plazofijo

Payload ejemplo:
  {"currencyCode":"01","channel":"HB","amount":1000000,"term":30}

El script itera montos (1M..10M) para 30 días, detecta si la TNA varía con el monto,
ejecuta 60/90 (según variación) y agrega 180 días forzando la TNA de 90d si existe.
Los valores monetarios y la TNA se convierten a floats y se guardan en `data/galicia_rates.json`.
"""

import argparse
import csv
import json
import requests
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Optional, List


API_URL = "https://www.galicia.ar/services/plazofijo"


def format_date_ddmmyyyy(dt: datetime) -> str:
    return dt.strftime("%d/%m/%Y")


def simulate(amount: int, term: int, currencyCode: str = "01", channel: str = "HB") -> Dict:
    payload = {
        "currencyCode": currencyCode,
        "channel": channel,
        "amount": amount,
        "term": term
    }
    # Headers replicando la petición real desde el sitio
    headers = {
        "Accept-Ranges": "bytes",
        "Cache-Control": "max-age=120,s-maxage=600,stale-while-revalidate=43200,stale-if-error=43200",
        "Content-Encoding": "gzip",
        "Content-Length": "171",
        "Content-Type": "application/json",
        "Option": "GetRate",
        "Origin": "https://www.galicia.ar",
        "Referer": "https://www.galicia.ar/personas/inversiones/plazo-fijo",
    }
    resp = requests.post(API_URL, json=payload, headers=headers, timeout=20)
    resp.raise_for_status()
    print(resp.json())
    return resp.json()


def parse_money(s: str) -> float:
    if s is None:
        return 0.0
    if isinstance(s, (int, float)):
        return float(s)
    s = str(s).strip()
    if not s:
        return 0.0
    try:
        normalized = s.replace('.', '').replace(',', '.')
        return float(normalized)
    except Exception:
        cleaned = ''.join(c for c in s if c.isdigit() or c in ',.')
        try:
            return float(cleaned.replace('.', '').replace(',', '.'))
        except Exception:
            return 0.0


def parse_tna(s: str) -> float:
    if s is None:
        return 0.0
    if isinstance(s, (int, float)):
        return float(s)
    s = str(s).strip()
    if not s:
        return 0.0
    try:
        return float(s.replace(',', '.'))
    except Exception:
        cleaned = ''.join(c for c in s if c.isdigit() or c in ',.')
        try:
            return float(cleaned.replace(',', '.'))
        except Exception:
            return 0.0


def run(montos: Optional[List[int]] = None, save_csv: bool = False):
    if montos is None:
        montos = list(range(1_000_000, 11_000_000, 1_000_000))
    timestamp = datetime.now().isoformat()
    out = {"timestamp": timestamp, "url": API_URL}
    pesos_list: List[Dict] = []

    # FASE 1: 30 días
    tasas_30 = []
    prev_tna = None
    monto_cambio_30d = None
    for monto in montos:
        try:
            print(f"[*] POST Galicia term=30 amount={monto}...")
            resp = simulate(monto, 30)
            # Respuesta estructura: {'meta':..., 'data': {...}, 'errors': []}
            data = resp.get('data', {}) if isinstance(resp, dict) else {}
            tna = parse_tna(data.get('tna'))
            importe = parse_money(data.get('totalAmount'))
            intereses = parse_money(data.get('interestAmount'))
            venc = data.get('expirationDate', format_date_ddmmyyyy(datetime.now() + timedelta(days=30)))

            pesos_list.append({
                'monto': float(monto),
                'plazo': '30 días',
                'tna': tna,
                'tea': None,
                'moneda': 'PESOS',
                'importe': importe,
                'intereses': intereses,
                'vencimiento': venc
            })
            tasas_30.append(tna)
            if prev_tna is not None and monto_cambio_30d is None and tna != prev_tna:
                monto_cambio_30d = monto
            prev_tna = tna
        except Exception as e:
            print(f"[-] Error Galicia 30d monto {monto}: {e}")

    tasa_varia = len(set(tasas_30)) > 1
    if not tasa_varia:
        montos_para_restantes = [montos[0]]
        print("[*] No varía la tasa con monto en 30d: usar solo monto mínimo para otros plazos")
    else:
        montos_para_restantes = montos
        print("[*] Varía la tasa con monto en 30d: usar todos los montos para otros plazos")

    # FASE 2: 60 y 90
    ninety_map = {}
    for plazo in [60, 90]:
        for monto in montos_para_restantes:
            try:
                print(f"[*] POST Galicia term={plazo} amount={monto}...")
                resp = simulate(monto, plazo)
                data = resp.get('data', {}) if isinstance(resp, dict) else {}
                tna = parse_tna(data.get('tna'))
                importe = parse_money(data.get('totalAmount'))
                intereses = parse_money(data.get('interestAmount'))
                venc = data.get('expirationDate', format_date_ddmmyyyy(datetime.now() + timedelta(days=plazo)))

                pesos_list.append({
                    'monto': float(monto),
                    'plazo': f"{plazo} días",
                    'tna': tna,
                    'tea': None,
                    'moneda': 'PESOS',
                    'importe': importe,
                    'intereses': intereses,
                    'vencimiento': venc
                })
                if plazo == 90:
                    ninety_map[monto] = tna
            except Exception as e:
                print(f"[-] Error Galicia {plazo}d monto {monto}: {e}")

    # FASE 3: 180 días (forzar TNA según 90d cuando existe)
    for monto in montos_para_restantes:
        try:
            print(f"[*] POST Galicia term=180 amount={monto}...")
            resp = simulate(monto, 180)
            data = resp.get('data', {}) if isinstance(resp, dict) else {}
            importe = parse_money(data.get('totalAmount'))
            intereses = parse_money(data.get('interestAmount'))
            venc = data.get('expirationDate', format_date_ddmmyyyy(datetime.now() + timedelta(days=180)))
            tna_90 = ninety_map.get(monto)
            tna = float(tna_90) if tna_90 is not None else parse_tna(data.get('tna'))

            pesos_list.append({
                'monto': float(monto),
                'plazo': '180 días',
                'tna': tna,
                'tea': None,
                'moneda': 'PESOS',
                'importe': importe,
                'intereses': intereses,
                'vencimiento': venc
            })
        except Exception as e:
            print(f"[-] Error Galicia 180d monto {monto}: {e}")

    out['analysis'] = {'tasa_varia_30d': tasa_varia, 'monto_cambio_30d': monto_cambio_30d}

    # Guardar resultado normalizado JSON
    p = Path('data')
    p.mkdir(parents=True, exist_ok=True)
    norm = {
        'timestamp': timestamp,
        'url': API_URL,
        'banco': 'GALICIA',
        'source_url': API_URL,
        'currencies': {'PESOS': pesos_list},
        'analysis': out['analysis']
    }
    out_path = p / 'galicia_rates_normalized.json'
    out_path.write_text(json.dumps(norm, indent=2, ensure_ascii=False), encoding='utf-8')
    print(f"[+] Guardado JSON normalizado en {out_path}")

    # Guardar CSV si se solicitó
    if save_csv:
        csv_dir = p / 'csv'
        csv_dir.mkdir(parents=True, exist_ok=True)
        csv_path = csv_dir / 'galicia_rates_normalized.csv'
        with csv_path.open('w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(["banco", "timestamp", "monto", "plazo", "tna", "tea", "moneda", "importe", "intereses", "vencimiento", "source_url"])
            for row in norm['currencies']['PESOS']:
                writer.writerow([
                    'GALICIA',
                    timestamp,
                    row.get('monto', ''),
                    row.get('plazo', ''),
                    row.get('tna', ''),
                    row.get('tea', ''),
                    row.get('moneda', 'PESOS'),
                    row.get('importe', ''),
                    row.get('intereses', ''),
                    row.get('vencimiento', ''),
                    API_URL
                ])
        print(f"[+] Guardado CSV en {csv_path}")


def main():
    parser = argparse.ArgumentParser(description="Scrape Galicia plazo fijo rates and export JSON/CSV")
    parser.add_argument("--save-csv", action="store_true", help="Guardar también CSV en data/csv/")
    parser.add_argument("--montos", nargs="*", type=int, help="Lista de montos a simular (ej: --montos 1000000 2000000)")
    args = parser.parse_args()
    montos = args.montos if args.montos else None
    run(montos=montos, save_csv=args.save_csv)


if __name__ == '__main__':
    main()
