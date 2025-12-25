import subprocess
import sys
import os
from pathlib import Path

SCRAPERS = [
    "scrape_creditoregional.py",
    "scrape_sanjuan.py",
    "scrape_bancochubut.py",
    "scrape_bancosantacruz.py",
    "scrape_pampa.py",
    "scrape_corrientes.py",
    "scrape_bibank.py",
    "scrape_brubank.py",
]

SCRAPERS_DIR = Path("scrapers")

def run(cmd):
    print(f"==> {cmd}")
    env = os.environ.copy()
    # Forzar UTF-8 para evitar UnicodeEncodeError en prints con símbolos
    env["PYTHONIOENCODING"] = "utf-8"
    proc = subprocess.run(
        [sys.executable, cmd],
        capture_output=True,
        text=True,
        env=env,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        print(f"[ERROR] {cmd}\n{proc.stderr}")
    else:
        print(proc.stdout.strip())

def main():
    # Ensure working directory is repo root
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    for s in SCRAPERS:
        script_path = SCRAPERS_DIR / s
        if script_path.exists():
            run(str(script_path))
        else:
            print(f"[WARN] No encontrado: {script_path}")

if __name__ == "__main__":
    main()
