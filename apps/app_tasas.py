"""
Flask app ligera para comparar tasas por plazo (PESOS) usando los CSV existentes.
Rutas:
  - /tasas : página HTML con selector de plazo (30/90/180) y tabla comparativa.
  - /api/compare?plazos=30,90 : JSON con TNA/TEA por banco y plazo.
"""

from flask import Flask, render_template, request, jsonify, redirect, url_for
from pathlib import Path
import csv
import glob
import os

app = Flask(__name__, template_folder='templates')

CSV_DIR = Path("data/processed/csv")


def load_csv_banks():
    banks = []
    for path in glob.glob(os.path.join(CSV_DIR, "*_rates.csv")):
        bank = os.path.basename(path).replace("_rates.csv", "")
        rows = []
        # Intentar leer como UTF-8 primero; si falla, usar latin-1 como fallback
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
    plazos_param = request.args.get("plazos", "30,90,180")
    try:
        plazos = [int(p) for p in plazos_param.split(",") if p.strip()]
    except Exception:
        plazos = [30, 90, 180]
    plazos = sorted(set(plazos))
    comparison = build_comparison(plazos)
    total_bancos = len(comparison)
    return render_template("tasas.html", comparison=comparison, plazos=plazos, total_bancos=total_bancos)


@app.route("/")
def root_redirect():
    return redirect(url_for("tasas_page"))


@app.route("/api/compare")
def api_compare():
    plazos_param = request.args.get("plazos", "30,90,180")
    try:
        plazos = [int(p) for p in plazos_param.split(",") if p.strip()]
    except Exception:
        plazos = [30, 90, 180]
    plazos = sorted(set(plazos))
    comparison = build_comparison(plazos)
    return jsonify({"plazos": plazos, "banks": comparison})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, debug=False)
