"""
Normaliza la salida de `data/santander_rates.json` al mismo formato usado por BBVA/Galicia.

Salida:
- `data/santander_rates_normalized.json` con estructura {timestamp, url, currencies: {PESOS: [...]}}
- `data/csv/santander_rates_normalized.csv` con columnas: monto,plazo,tna,tea,importe,intereses,vencimiento

"""
import json
from pathlib import Path
import csv


def load_input():
    p = Path('data') / 'santander_rates.json'
    if not p.exists():
        raise FileNotFoundError(p)
    return json.loads(p.read_text(encoding='utf-8'))


def normalize(data):
    timestamp = data.get('timestamp')
    url = data.get('url')
    rates = data.get('rates', [])

    pesos = []
    for r in rates:
        plazo = r.get('plazo')
        if plazo is None:
            continue
        entry = {
            'monto': None,
            'plazo': f"{plazo} días" if isinstance(plazo, int) else str(plazo),
            'tna': r.get('tna'),
            'tea': r.get('tea'),
            'importe': None,
            'intereses': None,
            'vencimiento': None
        }
        pesos.append(entry)

    out = {
        'timestamp': timestamp,
        'url': url,
        'currencies': {
            'PESOS': pesos
        }
    }
    return out


def write_outputs(normalized):
    p = Path('data')
    p.mkdir(parents=True, exist_ok=True)
    out_path = p / 'santander_rates_normalized.json'
    out_path.write_text(json.dumps(normalized, indent=2, ensure_ascii=False), encoding='utf-8')

    csv_dir = p / 'csv'
    csv_dir.mkdir(parents=True, exist_ok=True)
    csv_path = csv_dir / 'santander_rates_normalized.csv'
    with csv_path.open('w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['monto', 'plazo', 'tna', 'tea', 'importe', 'intereses', 'vencimiento'])
        for row in normalized['currencies']['PESOS']:
            writer.writerow([
                '' if row.get('monto') is None else row.get('monto'),
                row.get('plazo', ''),
                row.get('tna', ''),
                row.get('tea', ''),
                '' if row.get('importe') is None else row.get('importe'),
                '' if row.get('intereses') is None else row.get('intereses'),
                '' if row.get('vencimiento') is None else row.get('vencimiento')
            ])

    print(f"[+] Guardado JSON normalizado en {out_path}")
    print(f"[+] Guardado CSV normalizado en {csv_path}")


def main():
    data = load_input()
    norm = normalize(data)
    write_outputs(norm)


if __name__ == '__main__':
    main()
