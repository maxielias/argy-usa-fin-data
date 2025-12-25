"""Parsea un PDF local de Banco del Sol usando las funciones del scraper.
Uso: .venv\Scripts\python tools\parse_local_bancodelsol.py data/archivo.pdf
Si no se pasa archivo, usa el archivo conocido descargado en data/.
"""
import sys
from pathlib import Path

import importlib.util

scraper_path = Path('scrape_bancodelsol.py')
spec = importlib.util.spec_from_file_location('scrape_bancodelsol', str(scraper_path))
scr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scr)
extract_text_from_pdf = scr.extract_text_from_pdf
parse_rates_from_text = scr.parse_rates_from_text
save_outputs = scr.save_outputs

path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path('data/2025.12.05_Tarifario-Web_PF.v1-1.pdf')
if not path.exists():
    print('No existe', path)
    raise SystemExit(1)

text = extract_text_from_pdf(path)
results = parse_rates_from_text(text)
if not results:
    print('[!] No se encontraron tasas al parsear localmente')
else:
    print(f"[+] Encontradas {len(results)} filas")
    for r in results:
        print('-', r)

save_outputs(results, path, str(path))
