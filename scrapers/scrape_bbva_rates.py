"""
Scraper BBVA (vía API): reemplazo que utiliza el endpoint público de simulación.

Este script envía requests POST a:
  https://www.bbva.com.ar/openmarket/servicios/plazoFijo/simularIndividuo

Payload ejemplo:
  {"plazo":"30","monto":1000000,"fechaHasta":"07/01/2026","cliente":"si","moneda":"pesos"}

El response esperado contiene campos como `importe`, `interesGanado`, `tna`, `fechaFinalRecalculada`.
El script crea `data/bbva_rates.json` con la estructura usada previamente.
"""

import argparse
import csv
import json
import requests
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional


API_URL = "https://www.bbva.com.ar/openmarket/servicios/plazoFijo/simularIndividuo"


def format_date_ddmmyyyy(dt: datetime) -> str:
    return dt.strftime("%d/%m/%Y")


def simulate(plazo_dias: int, monto: int) -> Dict:
    """Hace POST al endpoint de BBVA y retorna el JSON parseado.

    plazo_dias: 30,60,90...
    monto: entero en pesos (ej. 1000000)
    """
    fecha_hasta = datetime.now() + timedelta(days=plazo_dias)
    payload = {
        "plazo": str(plazo_dias),
        "monto": monto,
        "fechaHasta": format_date_ddmmyyyy(fecha_hasta),
        "cliente": "si",
        "moneda": "pesos",
    }
    headers = {"Content-Type": "application/json"}
    resp = requests.post(API_URL, json=payload, headers=headers, timeout=20)
    resp.raise_for_status()
    return resp.json()


def parse_money(s: str) -> float:
    """Parsea un string con formato local ("1.017.260,27") a float 1017260.27.

    Si s ya es numérico, lo devuelve como float.
    """
    if s is None:
        return 0.0
    if isinstance(s, (int, float)):
        return float(s)
    s = str(s).strip()
    if not s:
        return 0.0
    # Remover puntos de miles y cambiar coma decimal por punto
    try:
        normalized = s.replace('.', '').replace(',', '.')
        return float(normalized)
    except Exception:
        # Intentar extraer dígitos
        cleaned = ''.join(c for c in s if c.isdigit() or c in ',.')
        try:
            return float(cleaned.replace('.', '').replace(',', '.'))
        except Exception:
            return 0.0


def parse_tna(s: str) -> float:
    """Convierte '21,00' o '21.00' a 21.0"""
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
        # Extraer números y coma/punto
        cleaned = ''.join(c for c in s if c.isdigit() or c in ',.')
        try:
            return float(cleaned.replace(',', '.'))
        except Exception:
            return 0.0


def run(montos: Optional[List[int]] = None, save_csv: bool = False):
    if montos is None:
        montos = list(range(1_000_000, 11_000_000, 1_000_000))
    plazos = [30, 60, 90]

    timestamp = datetime.now().isoformat()
    out = {
        "timestamp": timestamp,
        "url": API_URL,
    }
    pesos_list = []

    # Primera pasada: 30 días con todos los montos
    tasas_30 = []
    monto_cambio_30d = None
    prev_tna = None
    for monto in montos:
        try:
            print(f"[*] POST plazo=30 monto={monto}...")
            data = simulate(30, monto)
            raw_tna = data.get("tna", "")
            tna_f = parse_tna(raw_tna)
            importe_f = parse_money(data.get("importe", ""))
            interes_f = parse_money(data.get("interesGanado", ""))

            entry = {
                "monto": float(monto),
                "plazo": "30 días",
                "tna": tna_f,
                "importe": importe_f,
                "intereses": interes_f,
                "vencimiento": data.get("fechaFinalRecalculada", format_date_ddmmyyyy(datetime.now() + timedelta(days=30)))
            }
            pesos_list.append({
                "monto": entry["monto"],
                "plazo": entry["plazo"],
                "tna": entry["tna"],
                "tea": None,
                "moneda": "PESOS",
                "importe": entry["importe"],
                "intereses": entry["intereses"],
                "vencimiento": entry["vencimiento"]
            })
            tasas_30.append(tna_f)

            # Detectar primer monto donde cambia la tasa respecto al anterior
            if prev_tna is not None and monto_cambio_30d is None and tna_f != prev_tna:
                monto_cambio_30d = monto
            prev_tna = tna_f
        except Exception as e:
            print(f"[-] Error en simulación 30 días monto {monto}: {e}")

    # Decidir si varía la tasa con el monto en 30d
    tasa_varia = len(set(tasas_30)) > 1
    if not tasa_varia:
        print("[*] No varía la tasa con el monto en 30d -> usar solo primer monto para otros plazos")
        montos_para_restantes = [montos[0]]
    else:
        print("[*] Varía la tasa con el monto en 30d -> usar todos los montos para otros plazos")
        montos_para_restantes = montos

    # Resto de plazos: 60, 90
    ninety_map = {}  # mapa monto -> tna para 90d
    for plazo in [60, 90]:
        for monto in montos_para_restantes:
            try:
                print(f"[*] POST plazo={plazo} monto={monto}...")
                data = simulate(plazo, monto)
                raw_tna = data.get("tna", "")
                tna_f = parse_tna(raw_tna)
                importe_f = parse_money(data.get("importe", ""))
                interes_f = parse_money(data.get("interesGanado", ""))

                entry = {
                    "monto": float(monto),
                    "plazo": f"{plazo} días",
                    "tna": tna_f,
                    "importe": importe_f,
                    "intereses": interes_f,
                    "vencimiento": data.get("fechaFinalRecalculada", format_date_ddmmyyyy(datetime.now() + timedelta(days=plazo)))
                }
                pesos_list.append({
                    "monto": entry["monto"],
                    "plazo": entry["plazo"],
                    "tna": entry["tna"],
                    "tea": None,
                    "moneda": "PESOS",
                    "importe": entry["importe"],
                    "intereses": entry["intereses"],
                    "vencimiento": entry["vencimiento"]
                })

                if plazo == 90:
                    ninety_map[monto] = tna_f
            except Exception as e:
                print(f"[-] Error en simulación {plazo} días monto {monto}: {e}")

    # FASE adicional: 180 días -> forzar la misma TNA que en 90 días para cada monto (si existe)
    for monto in montos_para_restantes:
        try:
            print(f"[*] POST plazo=180 monto={monto} (se forzará TNA igual a 90d si existe)...")
            data = simulate(180, monto)
            importe_f = parse_money(data.get("importe", ""))
            interes_f = parse_money(data.get("interesGanado", ""))
            tna_90 = ninety_map.get(monto)
            # Si existe tna de 90d, forzarla; si no, tomar la del response
            if tna_90 is not None:
                tna_f = float(tna_90)
            else:
                tna_f = parse_tna(data.get("tna", ""))

            entry = {
                "monto": float(monto),
                "plazo": "180 días",
                "tna": tna_f,
                "importe": importe_f,
                "intereses": interes_f,
                "vencimiento": data.get("fechaFinalRecalculada", format_date_ddmmyyyy(datetime.now() + timedelta(days=180)))
            }
            pesos_list.append({
                "monto": entry["monto"],
                "plazo": entry["plazo"],
                "tna": entry["tna"],
                "tea": None,
                "moneda": "PESOS",
                "importe": entry["importe"],
                "intereses": entry["intereses"],
                "vencimiento": entry["vencimiento"]
            })
        except Exception as e:
            print(f"[-] Error en simulación 180 días monto {monto}: {e}")

    # Agregar análisis: si varió y el monto donde cambió (first occurrence)
    out["analysis"] = {
        "tasa_varia_30d": tasa_varia,
        "monto_cambio_30d": monto_cambio_30d
    }

    # Guardar resultado normalizado JSON
    p = Path("data")
    p.mkdir(parents=True, exist_ok=True)
    norm = {
        "timestamp": timestamp,
        "url": API_URL,
        "banco": "BBVA",
        "source_url": API_URL,
        "currencies": {"PESOS": pesos_list},
        "analysis": out["analysis"]
    }
    out_path = p / "bbva_rates_normalized.json"
    out_path.write_text(json.dumps(norm, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[+] Guardado JSON normalizado en {out_path}")

    # Guardar CSV si se solicitó
    if save_csv:
        csv_dir = p / "csv"
        csv_dir.mkdir(parents=True, exist_ok=True)
        csv_path = csv_dir / "bbva_rates_normalized.csv"
        with csv_path.open("w", newline='', encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["banco", "timestamp", "monto", "plazo", "tna", "tea", "moneda", "importe", "intereses", "vencimiento", "source_url"])
            for row in norm["currencies"]["PESOS"]:
                writer.writerow([
                    "BBVA",
                    timestamp,
                    row.get("monto", ""),
                    row.get("plazo", ""),
                    row.get("tna", ""),
                    row.get("tea", ""),
                    row.get("moneda", "PESOS"),
                    row.get("importe", ""),
                    row.get("intereses", ""),
                    row.get("vencimiento", ""),
                    API_URL
                ])
        print(f"[+] Guardado CSV en {csv_path}")


def main():
    parser = argparse.ArgumentParser(description="Scrape BBVA plazo fijo rates and export JSON/CSV")
    parser.add_argument("--save-csv", action="store_true", help="Guardar también CSV en data/csv/")
    parser.add_argument("--montos", nargs="*", type=int, help="Lista de montos a simular (ej: --montos 1000000 2000000)")
    args = parser.parse_args()
    montos = args.montos if args.montos else None
    run(montos=montos, save_csv=args.save_csv)


if __name__ == "__main__":
    main()
