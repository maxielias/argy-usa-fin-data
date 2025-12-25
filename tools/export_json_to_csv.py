"""
Exportador simple de JSON -> CSV para los scrapers BBVA y Galicia.
- Lee `data/bbva_rates.json` y `data/galicia_rates.json` si existen.
- Escribe CSVs en `data/csv/` con columnas: monto,plazo,tna,importe,intereses,vencimiento
- Mueve los JSON originales a `data/json/` para organización.

Uso:
  python tools/export_json_to_csv.py

"""
import json
from pathlib import Path
import csv
import shutil

DATA_DIR = Path('data')
JSON_DIR = DATA_DIR / 'json'
CSV_DIR = DATA_DIR / 'csv'

# Procesar todos los JSON en `data/` (excluyendo data/json/)



def ensure_dirs():
    DATA_DIR.mkdir(exist_ok=True)
    JSON_DIR.mkdir(parents=True, exist_ok=True)
    CSV_DIR.mkdir(parents=True, exist_ok=True)


def convert_file(src_path: Path):
    src = src_path
    if not src.exists():
        print(f"[-] No existe {src}, se saltea.")
        return

    print(f"[*] Leyendo {src}...")
    with src.open('r', encoding='utf-8') as f:
        data = json.load(f)

    # Normalizar distintas estructuras conocidas
    rows = []
    top_ts = data.get('timestamp') if isinstance(data, dict) else None
    url = data.get('url') if isinstance(data, dict) else None

    # Caso Santander: tiene 'rates' con {plazo,tna,tea,moneda,source_snippet}
    if isinstance(data, dict) and 'rates' in data:
        for r in data.get('rates', []):
            rows.append({
                'monto': None,
                'plazo': f"{r.get('plazo')} días" if isinstance(r.get('plazo'), int) else r.get('plazo'),
                'tna': r.get('tna'),
                'tea': r.get('tea'),
                'moneda': r.get('moneda', 'PESOS'),
                'importe': None,
                'intereses': None,
                'vencimiento': None,
                'timestamp': top_ts,
                'url': url
            })
    else:
        # Intentar extraer de currencies.PESOS
        try:
            pesos = data.get('currencies', {}).get('PESOS', []) if isinstance(data, dict) else []
        except Exception:
            pesos = []
        for item in pesos:
            rows.append({
                'monto': item.get('monto', None),
                'plazo': item.get('plazo', ''),
                'tna': item.get('tna', None),
                'tea': item.get('tea', None),
                'moneda': item.get('moneda', 'PESOS'),
                'importe': item.get('importe', item.get('monto_total', None)),
                'intereses': item.get('intereses', None),
                'vencimiento': item.get('vencimiento', None),
                'timestamp': top_ts,
                'url': url
            })

    if not rows:
        print(f"[!] No se encontraron filas para {src}.")
    else:
        # Construir JSON normalizado
        # Inferir banco para metadata
        json_name = src.name
        banco = 'UNKNOWN'
        if 'bbva' in json_name.lower():
            banco = 'BBVA'
        if 'galicia' in json_name.lower():
            banco = 'Galicia'
        if 'santander' in json_name.lower():
            banco = 'Santander'
        if 'bna' in json_name.lower() or 'nacion' in json_name.lower():
            banco = 'BNA'
        if 'uala' in json_name.lower():
            banco = 'UALA'
        if 'macro' in json_name.lower() or 'macro' in json_name.lower():
            banco = 'MACRO'
        if 'credicoop' in json_name.lower():
            banco = 'CREDICOOP'
        if 'icbc' in json_name.lower():
            banco = 'ICBC'
        if 'banco' in json_name.lower() and 'sol' in json_name.lower():
            banco = 'BANCO DEL SOL'
        if 'naranja' in json_name.lower() or 'naranja' in json_name.lower():
            banco = 'NARANJA X'

        norm = {
            'timestamp': top_ts,
            'url': url,
            'banco': banco,
            'source_url': url,
            'currencies': {'PESOS': []}
        }
        for r in rows:
            norm['currencies']['PESOS'].append({
                'monto': r.get('monto'),
                'plazo': r.get('plazo'),
                'tna': r.get('tna'),
                'tea': r.get('tea'),
                'moneda': r.get('moneda', 'PESOS'),
                'importe': r.get('importe'),
                'intereses': r.get('intereses'),
                'vencimiento': r.get('vencimiento')
            })

        # Guardar JSON normalizado (si el src ya es '*_normalized.json' no agregar sufijo)
        if src.stem.endswith('_normalized'):
            out_norm_path = DATA_DIR / src.name
        else:
            out_norm_path = DATA_DIR / (src.stem + '_normalized.json')
        out_norm_path.write_text(json.dumps(norm, indent=2, ensure_ascii=False), encoding='utf-8')

        # Nombre CSV basado en JSON filename (evitar doble sufijo '_normalized')
        if src.stem.endswith('_normalized'):
            csv_path = CSV_DIR / (src.stem + '.csv')
        else:
            csv_path = CSV_DIR / (src.stem + '_normalized.csv')
        print(f"[*] Escribiendo CSV en {csv_path} ({len(rows)} filas)...")
        with csv_path.open('w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            # Cabeceras estandarizadas
            writer.writerow(['banco', 'timestamp', 'monto', 'plazo', 'tna', 'tea', 'moneda', 'importe', 'intereses', 'vencimiento', 'source_url'])
            banco = 'UNKNOWN'
            json_name = src.name
            if 'bbva' in json_name.lower():
                banco = 'BBVA'
            if 'galicia' in json_name.lower():
                banco = 'Galicia'
            if 'santander' in json_name.lower():
                banco = 'Santander'
            if 'bna' in json_name.lower() or 'nacion' in json_name.lower():
                banco = 'BNA'
            if 'uala' in json_name.lower():
                banco = 'UALA'
            if 'macro' in json_name.lower():
                banco = 'MACRO'
            if 'credicoop' in json_name.lower():
                banco = 'CREDICOOP'
            if 'icbc' in json_name.lower():
                banco = 'ICBC'
            if 'banco' in json_name.lower() and 'sol' in json_name.lower():
                banco = 'BANCO DEL SOL'
            if 'naranja' in json_name.lower() or 'naranja' in json_name.lower():
                banco = 'NARANJA X'

            for r in rows:
                writer.writerow([
                    banco,
                    r.get('timestamp', ''),
                    r.get('monto', ''),
                    r.get('plazo', ''),
                    r.get('tna', ''),
                    r.get('tea', ''),
                    r.get('moneda', ''),
                    r.get('importe', ''),
                    r.get('intereses', ''),
                    r.get('vencimiento', ''),
                    r.get('url', '')
                ])

    # Mover JSON original a data/json/
    json_name = src.name
    from datetime import datetime
    ts = datetime.now().strftime('%Y%m%d%H%M%S')
    if src.parent.resolve() == JSON_DIR.resolve():
        # Ya está en data/json; renombrar con sufijo timestamp
        dest = JSON_DIR / f"{json_name}.{ts}"
    else:
        dest = JSON_DIR / json_name
        if dest.exists():
            dest = JSON_DIR / f"{json_name}.{ts}"

    print(f"[*] Moviendo {src} -> {dest}")
    shutil.move(str(src), str(dest))


if __name__ == '__main__':
    ensure_dirs()
    # Descubrir archivos JSON en data/ y en data/json/
    json_files = [p for p in DATA_DIR.glob('*.json') if p.is_file()]
    json_files += [p for p in JSON_DIR.glob('*.json') if p.is_file()]
    if not json_files:
        print('[!] No hay archivos JSON para procesar.')
    for p in json_files:
        try:
            convert_file(p)
        except Exception as e:
            print(f"[-] Error procesando {p.name}: {e}")
    print('[+] Conversión completada.')
