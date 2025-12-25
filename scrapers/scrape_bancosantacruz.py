"""
Scraper para tasas de plazo fijo de Banco Santa Cruz
Extrae tasas desde PDF de comisiones y tasas
"""

import requests
from PyPDF2 import PdfReader
import json
import csv
import re
from datetime import datetime
from pathlib import Path
import argparse
import urllib3

# Desactivar advertencias de SSL
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

PDF_URL = "https://assets.ctfassets.net/h7wmg0jhythh/2XwTsMaeW4Fa5B0eES4cQP/4ef4d773a5e128dc89a3be30accbdbac/BSCTasasWebPasivas.pdf"
BANCO_SANTACRUZ_URL = "https://www.bancosantacruz.com/comisiones-y-tasas"

TARGET_SECTIONS = {
    "PLAZO FIJO EN PESOS SECTOR PRIVADO NO FINANCIERO": "privado",
    "PLAZO FIJO EN PESOS ATM/HOME BANKING PERSONAS HUMANAS Y JURIDICA": "atm_home",
}

def download_pdf(url, output_file="data/bancosantacruz.pdf"):
    print(f"Descargando PDF: {url}")
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    response = requests.get(url, headers=headers, timeout=30, verify=False)
    response.raise_for_status()
    Path(output_file).parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, "wb") as f:
        f.write(response.content)
    print(f"PDF descargado: {output_file}")
    return output_file

def extract_text_from_pdf(pdf_path):
    print(f"Extrayendo texto del PDF: {pdf_path}")
    reader = PdfReader(pdf_path)
    text = ""
    for page in reader.pages:
        page_text = page.extract_text()
        if page_text:
            text += page_text + "\n"
    print(f"Texto extraído: {len(text)} caracteres")
    return text

def parse_plazo_fijo_rates(text):
    print("\nBuscando tasas de plazo fijo en pesos (personas humanas/jurídicas)...")
    lines = text.split("\n")

    pattern = r"DE\s*(\d+)\s*A\s*(\d+)\s*D[IÍ]AS\s+([0-9.,]+)%\s+([0-9.,]+)%"
    blocks = []
    current_block = []

    for line in lines:
        match = re.search(pattern, line, re.IGNORECASE)
        if match:
            plazo_min = int(match.group(1))
            plazo_max = int(match.group(2))
            tna = float(match.group(3).replace(",", "."))
            tea = float(match.group(4).replace(",", "."))
            current_block.append((plazo_min, plazo_max, tna, tea))
        else:
            if current_block:
                blocks.append(current_block)
                current_block = []
    if current_block:
        blocks.append(current_block)

    # Ordenar bloques por TNA promedio (desc) y quedarnos con los dos primeros
    scored_blocks = []
    for idx, block in enumerate(blocks):
        if not block:
            continue
        avg_tna = sum(x[2] for x in block) / len(block)
        scored_blocks.append((avg_tna, idx, block))

    scored_blocks.sort(reverse=True, key=lambda x: x[0])

    selected_blocks = []
    for avg_tna, idx, block in scored_blocks:
        if avg_tna < 10:  # descartar bloques de dólares / tasas bajas
            continue
        selected_blocks.append(block)
        if len(selected_blocks) == 2:
            break

    label_map = ["privado", "atm_home"]
    rates = []
    for i, block in enumerate(selected_blocks):
        section_label = label_map[i] if i < len(label_map) else f"bloque_{i}"
        for plazo_min, plazo_max, tna, tea in block:
            rate_entry = {
                "plazo": f"{plazo_min}-{plazo_max} días",
                "plazo_min": plazo_min,
                "plazo_max": plazo_max,
                "plazo_promedio": round((plazo_min + plazo_max) / 2),
                "tna": tna,
                "tea": tea,
                "moneda": "PESOS",
                "tipo": "Plazo Fijo" if section_label == "privado" else "Plazo Fijo ATM/Home",
                "vigencia": datetime.now().strftime("%d/%m/%Y"),
            }
            rates.append(rate_entry)
            print(f"  - [{section_label}] {plazo_min}-{plazo_max} días: TNA={tna}% TEA={tea}%")

    rates.sort(key=lambda x: (x["tipo"], x["plazo_min"]))
    print(f"\n✅ Total tasas PESOS capturadas: {len(rates)}")
    return rates

def save_to_json(rates, output_dir="data"):
    output_dir = Path(output_dir)
    output_dir.mkdir(exist_ok=True)

    basic_output = {
        "timestamp": datetime.now().isoformat(),
        "banco": "BANCOSANTACRUZ",
        "source_url": BANCO_SANTACRUZ_URL,
        "pdf_url": PDF_URL,
        "rates": rates,
    }
    basic_file = output_dir / "bancosantacruz_rates.json"
    with open(basic_file, "w", encoding="utf-8") as f:
        json.dump(basic_output, f, indent=2, ensure_ascii=False)
    print(f"\nGuardado formato básico: {basic_file}")

    json_dir = output_dir / "json"
    json_dir.mkdir(exist_ok=True)
    normalized_output = {
        "timestamp": datetime.now().isoformat(),
        "url": BANCO_SANTACRUZ_URL,
        "banco": "BANCOSANTACRUZ",
        "source_type": "pdf",
        "source_url": PDF_URL,
        "currencies": {
            "PESOS": rates,
        },
    }
    normalized_file = json_dir / "bancosantacruz_rates_normalized.json"
    with open(normalized_file, "w", encoding="utf-8") as f:
        json.dump(normalized_output, f, indent=2, ensure_ascii=False)
    print(f"Guardado formato normalizado: {normalized_file}")
    return basic_file, normalized_file

def save_to_csv(rates, output_dir="data"):
    csv_dir = Path(output_dir) / "csv"
    csv_dir.mkdir(parents=True, exist_ok=True)
    csv_file = csv_dir / "bancosantacruz_rates.csv"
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
    parser = argparse.ArgumentParser(description="Scraper de tasas de Banco Santa Cruz")
    parser.add_argument("--output-dir", default="data", help="Directorio de salida (default: data)")
    args = parser.parse_args()
    try:
        pdf_file = download_pdf(PDF_URL)
        text = extract_text_from_pdf(pdf_file)
        rates = parse_plazo_fijo_rates(text)
        if not rates:
            print("\n⚠️ No se encontraron tasas. Primeros 1500 chars:")
            print(text[:1500])
            return
        save_to_json(rates, args.output_dir)
        save_to_csv(rates, args.output_dir)
        print(f"\n✅ Scraping completado exitosamente")
        print(f"Total tasas PESOS extraídas: {len(rates)}")
        print("\nResumen de tasas:")
        for rate in rates:
            print(f"  - {rate['plazo']}: TNA={rate['tna']}% TEA={rate['tea']}% ({rate['tipo']})")
    except Exception as e:
        print(f"Error durante el scraping: {e}")
        import traceback
        traceback.print_exc()
        return 1
    return 0

if __name__ == "__main__":
    exit(main())
