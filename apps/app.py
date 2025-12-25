from flask import Flask, render_template, jsonify, request, redirect, url_for
from pathlib import Path
import json
import csv
import glob
import os

app = Flask(__name__, template_folder='templates')

DATA_DIR = Path('data/processed')
JSON_DIR = DATA_DIR / 'json'
CSV_DIR = DATA_DIR / 'csv'


def load_all_rates():
    banks = []
    if not CSV_DIR.exists():
        return banks
    for csv_file in CSV_DIR.glob('*_rates.csv'):
        bank = csv_file.stem.replace('_rates','')
        rows = []
        # Intentar leer como UTF-8, si falla usar latin-1
        try:
            with csv_file.open(encoding='utf-8', errors='strict') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    rows.append(row)
        except Exception:
            try:
                with csv_file.open(encoding='latin-1', errors='replace') as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        rows.append(row)
            except Exception:
                # si no se puede leer, seguir al siguiente archivo
                continue
        banks.append({
            'bank': bank,
            'count': len(rows),
            'rates': rows
        })
    return banks


@app.route('/')
def index():
    banks = load_all_rates()
    total = sum(b['count'] for b in banks)
    return render_template('index.html', banks=banks, total=total)


@app.route('/api/rates')
def api_rates():
    return jsonify(load_all_rates())


def load_csv_banks():
    """Cargar bancos desde CSV (para tasas por plazo)"""
    banks = []
    for path in glob.glob(os.path.join(CSV_DIR, "*_rates.csv")):
        bank = os.path.basename(path).replace("_rates.csv", "")
        rows = []
        try:
            with open(path, newline='', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    rows.append(row)
        except UnicodeDecodeError:
            with open(path, newline='', encoding='latin-1') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    rows.append(row)
        banks.append({"bank": bank, "rates": rows})
    return banks


def pick_rate_for_plazo(rows, target_plazo):
    """Extraer tasa para un plazo específico"""
    best = None
    for r in rows:
        if (r.get("moneda") or "").upper() != "PESOS":
            continue
        try:
            pmin = int(float(r.get("plazo_min", 0)))
            pmax = int(float(r.get("plazo_max", 0)))
            tna = float(r.get("tna"))
            tea = float(r.get("tea"))
        except Exception:
            continue

        if pmin <= target_plazo <= pmax:
            if best is None or pmin < best["plazo_min"]:
                best = {
                    "plazo_min": pmin,
                    "plazo_max": pmax,
                    "tna": tna,
                    "tea": tea,
                    "vigencia": r.get("vigencia", ""),
                    "tipo": r.get("tipo", ""),
                }
        elif pmin == target_plazo == pmax:
            best = {
                "plazo_min": pmin,
                "plazo_max": pmax,
                "tna": tna,
                "tea": tea,
                "vigencia": r.get("vigencia", ""),
                "tipo": r.get("tipo", ""),
            }
    return best


def build_comparison(plazos):
    """Construir tabla comparativa de tasas por plazo"""
    banks = load_csv_banks()
    comparison = []
    for b in banks:
        entry = {"bank": b["bank"], "plazos": {}}
        for p in plazos:
            rate = pick_rate_for_plazo(b["rates"], p)
            if rate:
                entry["plazos"][p] = rate
        comparison.append(entry)
    return comparison


@app.route("/tasas")
def tasas_page():
    """Página de comparativa de tasas por plazo"""
    plazos_param = request.args.get("plazos", "30,90,180")
    try:
        plazos = [int(p) for p in plazos_param.split(",") if p.strip()]
    except Exception:
        plazos = [30, 90, 180]
    plazos = sorted(set(plazos))
    comparison = build_comparison(plazos)
    total_bancos = len(comparison)
    return render_template("tasas.html", comparison=comparison, plazos=plazos, total_bancos=total_bancos)


@app.route("/api/compare")
def api_compare():
    """API: retorna comparativa JSON de tasas"""
    plazos_param = request.args.get("plazos", "30,90,180")
    try:
        plazos = [int(p) for p in plazos_param.split(",") if p.strip()]
    except Exception:
        plazos = [30, 90, 180]
    plazos = sorted(set(plazos))
    comparison = build_comparison(plazos)
    return jsonify({"plazos": plazos, "banks": comparison})


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
