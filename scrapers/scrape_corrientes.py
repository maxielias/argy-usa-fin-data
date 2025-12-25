"""
Scraper para tasas de plazo fijo de Banco de Corrientes mediante simulador web.
Usa Playwright para completar monto y plazo, calcular y leer TNA/TEA.
"""

import json
import csv
import re
import argparse
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright

URL = "https://www.bancodecorrientes.com.ar/personas/inversiones/simulador-plazo-fijo"


def scrape_simulator(monto: str = "1000000", plazo_dias: str = "30"):
    rates = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(URL, wait_until="networkidle", timeout=60000)

        page.wait_for_selector("#inputMonto", timeout=20000)
        page.fill("#inputMonto", monto)
        page.fill("#inputPlazo", plazo_dias)

        page.click("#btnCalcularPlazoFijo")
        page.wait_for_selector("#tnaTabla", timeout=20000)

        plazo_text = page.inner_text("#plazoTabla").strip()
        tna_text = page.inner_text("#tnaTabla").strip()
        tea_text = page.inner_text("#teaTabla").strip()

        # Intentar volver y limpiar (opcional)
        try:
            if page.is_visible("#btnVolverPlazoFijo"):
                page.click("#btnVolverPlazoFijo")
            if page.is_visible("#btnLimpiarPlazoFijo"):
                page.click("#btnLimpiarPlazoFijo")
        except Exception:
            pass

        browser.close()

        plazo_match = re.search(r"(\d+)", plazo_text)
        tna_match = re.search(r"([0-9.,]+)", tna_text)
        tea_match = re.search(r"([0-9.,]+)", tea_text)

        if plazo_match and tna_match and tea_match:
            plazo = int(plazo_match.group(1))
            tna = float(tna_match.group(1).replace(",", "."))
            tea = float(tea_match.group(1).replace(",", "."))
            rate_entry = {
                "plazo": f"{plazo} días",
                "plazo_min": plazo,
                "plazo_max": plazo,
                "plazo_promedio": plazo,
                "tna": tna,
                "tea": tea,
                "moneda": "PESOS",
                "tipo": "Plazo Fijo",
                "vigencia": datetime.now().strftime("%d/%m/%Y"),
            }
            rates.append(rate_entry)
            print(f"  - {plazo} días: TNA={tna}% TEA={tea}%")

    return rates


def save_to_json(rates, output_dir="data"):
    output_dir = Path(output_dir)
    output_dir.mkdir(exist_ok=True)

    basic_output = {
        "timestamp": datetime.now().isoformat(),
        "banco": "CORRIENTES",
        "source_url": URL,
        "rates": rates,
    }
    basic_file = output_dir / "corrientes_rates.json"
    with open(basic_file, "w", encoding="utf-8") as f:
        json.dump(basic_output, f, indent=2, ensure_ascii=False)
    print(f"\nGuardado formato básico: {basic_file}")

    json_dir = output_dir / "json"
    json_dir.mkdir(exist_ok=True)
    normalized_output = {
        "timestamp": datetime.now().isoformat(),
        "url": URL,
        "banco": "CORRIENTES",
        "source_type": "simulator",
        "source_url": URL,
        "currencies": {"PESOS": rates},
    }
    normalized_file = json_dir / "corrientes_rates_normalized.json"
    with open(normalized_file, "w", encoding="utf-8") as f:
        json.dump(normalized_output, f, indent=2, ensure_ascii=False)
    print(f"Guardado formato normalizado: {normalized_file}")

    return basic_file, normalized_file


def save_to_csv(rates, output_dir="data"):
    csv_dir = Path(output_dir) / "csv"
    csv_dir.mkdir(parents=True, exist_ok=True)
    csv_file = csv_dir / "corrientes_rates.csv"

    if rates:
        fieldnames = [
            "plazo",
            "plazo_min",
            "plazo_max",
            "plazo_promedio",
            "tna",
            "tea",
            "moneda",
            "tipo",
            "vigencia",
        ]
        with open(csv_file, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rates)
    print(f"Guardado CSV: {csv_file}")
    return csv_file


def main():
    parser = argparse.ArgumentParser(description="Scraper de simulador de plazo fijo Banco de Corrientes")
    parser.add_argument("--output-dir", default="data", help="Directorio de salida (default: data)")
    parser.add_argument("--monto", default="1000000", help="Monto a simular (solo números, default 1000000)")
    parser.add_argument("--plazo", default="30", help="Plazo en días para simular (default 30)")
    args = parser.parse_args()

    try:
        rates = scrape_simulator(args.monto, args.plazo)
        if not rates:
            print("\n⚠️ No se encontraron tasas")
            return

        save_to_json(rates, output_dir=args.output_dir)
        save_to_csv(rates, output_dir=args.output_dir)

        print("\n✅ Scraping completado exitosamente")
        print(f"Total tasas extraídas: {len(rates)}")
    except Exception as e:
        print(f"Error durante el scraping: {e}")
        import traceback
        traceback.print_exc()
        return 1

    return 0


if __name__ == "__main__":
    exit(main())
