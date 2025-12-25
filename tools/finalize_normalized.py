"""
Finaliza archivos normalizados: crea nombres estables para los JSON normalizados
en `data/json/` como `bbva_rates_normalized.json`, `galicia_rates_normalized.json`,
`santander_rates_normalized.json` seleccionando la versión más reciente si hay varias.
"""
from pathlib import Path
import shutil

DATA_JSON = Path('data') / 'json'

def pick_latest(pattern_prefix):
    candidates = list(DATA_JSON.glob(f"{pattern_prefix}*normalized*.json"))
    if not candidates:
        # también aceptar archivos que terminen en .json.<timestamp>
        candidates = list(DATA_JSON.glob(f"{pattern_prefix}*.json*"))
    if not candidates:
        return None
    candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return candidates[0]

def ensure(name_prefix, dest_name):
    src = pick_latest(name_prefix)
    if not src:
        print(f"[!] No se encontró archivo para {name_prefix}")
        return
    dest = DATA_JSON / dest_name
    try:
        # Forzar copia sobrescribiendo el destino si existe
        shutil.copy2(src, dest)
        print(f"[*] Copiado {src.name} -> {dest.name} (sobrescrito si existía)")
    except shutil.SameFileError:
        print(f"[*] {src.name} y {dest.name} son el mismo archivo; se omite copia.")
    except Exception as e:
        print(f"[-] No se pudo copiar {src} -> {dest}: {e}")

def main():
    ensure('bbva_rates', 'bbva_rates_normalized.json')
    ensure('galicia_rates', 'galicia_rates_normalized.json')
    ensure('santander_rates', 'santander_rates_normalized.json')
    ensure('bna_rates', 'bna_rates_normalized.json')
    ensure('uala_rates', 'uala_rates_normalized.json')
    ensure('bancodelsol_rates', 'bancodelsol_rates_normalized.json')
    ensure('macro_rates', 'macro_rates_normalized.json')
    ensure('credicoop_rates', 'credicoop_rates_normalized.json')
    ensure('icbc_rates', 'icbc_rates_normalized.json')

if __name__ == '__main__':
    main()
