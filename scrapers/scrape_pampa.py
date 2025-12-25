"""
Scraper para tasas de plazo fijo de Banco de La Pampa.
Extrae tasas desde el bloque de Plazo Fijo en la página principal.
"""

import requests
from bs4 import BeautifulSoup
import json
import csv
import re
from datetime import datetime
from pathlib import Path
import argparse
import urllib3

# Desactivar advertencias de SSL
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

PAMPA_URL = "https://www.bancodelapampa.com.ar/"


def fetch_page(url: str) -> str:
    print(f"Descargando página: {url}")
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    response = requests.get(url, headers=headers, timeout=30, verify=False)
    response.raise_for_status()
    response.encoding = "utf-8"
    print(f"Página descargada: {len(response.text)} caracteres")
    return response.text


def parse_rates(html_content: str):
    soup = BeautifulSoup(html_content, "html.parser")
    rates = []
    currencies = {"PESOS": [], "DOLARES": []}
    vigencia = None

    blocks = soup.find_all("div", class_="ContenidoPreciosHome")
    target_block = None
    for block in blocks:
        h3 = block.find("h3")
        if h3 and "Plazo Fijo" in h3.get_text():
            target_block = block
            break

    if not target_block:
        print("⚠️ No se encontró el bloque de Plazo Fijo")
        return rates

    # Obtener vigencia
    date_p = target_block.find(string=re.compile(r"Fecha\s*:\s*"))
    if date_p:
        date_text = date_p.strip()
        match_date = re.search(r"Fecha\s*:\s*([0-9./-]+)", date_text)
        if match_date:
            vigencia = match_date.group(1).replace("/", ".")
            print(f"Vigencia detectada: {vigencia}")

    current_currency = "PESOS"

    paragraphs = target_block.find_all("p")
    pattern = re.compile(r"(\d+)\s*d[ií]as\s*([0-9.,]+)%\s*TNA\s*/\s*([0-9.,]+)%\s*TEA", re.IGNORECASE)

    for p in paragraphs:
        text = p.get_text(" ", strip=True)
        lower = text.lower()
        if "electrónico en pesos" in lower or "electronico en pesos" in lower:
            current_currency = "PESOS"
            continue
        if "en dólares" in lower or "en dolares" in lower:
            current_currency = "DOLARES"
            continue

        match = pattern.search(text)
        if match:
            plazo = int(match.group(1))
            tna = float(match.group(2).replace(",", "."))
            tea = float(match.group(3).replace(",", "."))

            rate_entry = {
                "plazo": f"{plazo} días",
                "plazo_min": plazo,
                "plazo_max": plazo,
                "plazo_promedio": plazo,
                "tna": tna,
                "tea": tea,
                "moneda": "PESOS" if current_currency == "PESOS" else "DOLARES",
                "tipo": "Plazo Fijo",
                "vigencia": vigencia or datetime.now().strftime("%d/%m/%Y"),
            }

            currencies["PESOS" if current_currency == "PESOS" else "DOLARES"].append(rate_entry)
            rates.append(rate_entry)
            print(f"  - ({current_currency}) {plazo} días: TNA={tna}% TEA={tea}%")

    rates.sort(key=lambda x: (x["moneda"], x["plazo_min"]))
    print(f"\n✅ Total tasas extraídas: {len(rates)}")
    return rates, currencies, vigencia


def save_to_json(rates, currencies, vigencia, output_dir="data"):
    output_dir = Path(output_dir)
    output_dir.mkdir(exist_ok=True)

    basic_output = {
        "timestamp": datetime.now().isoformat(),
        "banco": "PAMPA",
        "source_url": PAMPA_URL,
        "vigencia": vigencia,
        "rates": rates,
    }
    basic_file = output_dir / "pampa_rates.json"
    with open(basic_file, "w", encoding="utf-8") as f:
        json.dump(basic_output, f, indent=2, ensure_ascii=False)
    print(f"\nGuardado formato básico: {basic_file}")

    json_dir = output_dir / "json"
    json_dir.mkdir(exist_ok=True)
    normalized_output = {
        "timestamp": datetime.now().isoformat(),
        "url": PAMPA_URL,
        "banco": "PAMPA",
        "source_type": "html",
        "source_url": PAMPA_URL,
        "vigencia": vigencia,
        "currencies": {k: v for k, v in currencies.items() if v},
    }
    normalized_file = json_dir / "pampa_rates_normalized.json"
    with open(normalized_file, "w", encoding="utf-8") as f:
        json.dump(normalized_output, f, indent=2, ensure_ascii=False)
    print(f"Guardado formato normalizado: {normalized_file}")
    return basic_file, normalized_file


def save_to_csv(rates, output_dir="data"):
    csv_dir = Path(output_dir) / "csv"
    csv_dir.mkdir(parents=True, exist_ok=True)
    csv_file = csv_dir / "pampa_rates.csv"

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
    parser = argparse.ArgumentParser(description="Scraper de tasas de Banco de La Pampa")
    parser.add_argument("--output-dir", default="data", help="Directorio de salida (default: data)")
    args = parser.parse_args()

    try:
        html_content = fetch_page(PAMPA_URL)
        rates, currencies, vigencia = parse_rates(html_content)

        if not rates:
            print("\n⚠️ No se encontraron tasas")
            return

        save_to_json(rates, currencies, vigencia, args.output_dir)
        save_to_csv(rates, args.output_dir)

        print("\n✅ Scraping completado exitosamente")
        print(f"Total tasas extraídas: {len(rates)}")
        for rate in rates:
            print(f"  - ({rate['moneda']}) {rate['plazo']}: TNA={rate['tna']}% TEA={rate['tea']}%")

    except Exception as e:
        print(f"Error durante el scraping: {e}")
        import traceback
        traceback.print_exc()
        return 1

    return 0


if __name__ == "__main__":
    exit(main())
