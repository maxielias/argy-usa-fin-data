"""
Limpiar `data/json/` dejando sólo la versión más reciente por prefijo de banco.
Busca archivos que empiecen por los prefijos indicados y conserva sólo el más
reciente (por mtime), elimina los demás.

Uso:
  .\.venv\Scripts\python tools\clean_json_archive.py
"""
from pathlib import Path
import os

DATA_JSON = Path('data') / 'json'
PREFIXES = ['bbva_rates', 'galicia_rates', 'santander_rates', 'bna_rates', 'uala_rates']

def main():
    if not DATA_JSON.exists():
        print('[!] No existe data/json/; nada que limpiar')
        return
    for prefix in PREFIXES:
        files = sorted(DATA_JSON.glob(f"{prefix}*.json*"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not files:
            continue
        keep = files[0]
        print(f"[*] Para {prefix} conservar: {keep.name}")
        to_remove = files[1:]
        for f in to_remove:
            try:
                print(f"    Eliminando {f.name}")
                f.unlink()
            except Exception as e:
                print(f"    No se pudo eliminar {f.name}: {e}")

if __name__ == '__main__':
    main()
