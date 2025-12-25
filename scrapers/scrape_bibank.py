"""
Scraper para tasas de plazo fijo de BiBank (texto en página web)
Extrae la TNA/TEA informada en el párrafo legal.
"""

import requests
from bs4 import BeautifulSoup
import re
import json
import csv
from pathlib import Path
from datetime import datetime
import argparse
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

BIBANK_URL = "https://bibank.com.ar/plazo-fijo-personas/"


def fetch_page(url: str) -> str:
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    resp = requests.get(url, headers=headers, timeout=30, verify=False)
    resp.raise_for_status()
    resp.encoding = "utf-8"
    return resp.text


def parse_rates(html: str):
    soup = BeautifulSoup(html, "html.parser")
    paragraphs = soup.find_all("p")

    tna = None
    tea = None
    vigencia = None

    pattern_rate = re.compile(r"TASA NOMINAL ANUAL\s*([0-9.,]+)%.*?TASA EFECTIVA ANUAL\s*([0-9.,]+)%", re.IGNORECASE)
    pattern_vigencia = re.compile(r"VIGENCIA DE TASAS DESDE EL\s*([0-9/.-]+)\s*HASTA EL\s*([0-9/.-]+)", re.IGNORECASE)

    for p in paragraphs:
        text = " ".join(p.stripped_strings)
        if not text:
            continue
        if tna is None or tea is None:
            m = pattern_rate.search(text)
            if m:
                tna = float(m.group(1).replace(",", "."))
                tea = float(m.group(2).replace(",", "."))
        if vigencia is None:
            v = pattern_vigencia.search(text)
            if v:
                vigencia = f"{v.group(1)} - {v.group(2)}"

    rates = []
    if tna is not None and tea is not None:
        rate = {
            "plazo": "30 días",
            "plazo_min": 30,
            "plazo_max": 30,
            "plazo_promedio": 30,
            "tna": tna,
            "tea": tea,
            "moneda": "PESOS",
            "tipo": "Plazo Fijo WEB",
            "vigencia": vigencia or datetime.now().strftime("%d/%m/%Y"),
        }
        rates.append(rate)
    return rates


def save_outputs(rates, output_dir="data"):
    out_dir = Path(output_dir)
    out_dir.mkdir(exist_ok=True)

    basic = {
        "timestamp": datetime.now().isoformat(),
        "banco": "BIBANK",
        "source_url": BIBANK_URL,
        "rates": rates,
    }
    basic_file = out_dir / "bibank_rates.json"
    basic_file.write_text(json.dumps(basic, indent=2, ensure_ascii=False), encoding="utf-8")

    json_dir = out_dir / "json"
    json_dir.mkdir(exist_ok=True)
    normalized = {
        "timestamp": datetime.now().isoformat(),
        "url": BIBANK_URL,
        "banco": "BIBANK",
        "source_type": "html_text",
        "source_url": BIBANK_URL,
        "currencies": {"PESOS": rates},
    }
    normalized_file = json_dir / "bibank_rates_normalized.json"
    normalized_file.write_text(json.dumps(normalized, indent=2, ensure_ascii=False), encoding="utf-8")

    csv_dir = out_dir / "csv"
    csv_dir.mkdir(parents=True, exist_ok=True)
    csv_file = csv_dir / "bibank_rates.csv"
    if rates:
        fields = ["plazo","plazo_min","plazo_max","plazo_promedio","tna","tea","moneda","tipo","vigencia"]
        with csv_file.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(rates)

    return basic_file, normalized_file, csv_file


def main():
    parser = argparse.ArgumentParser(description="Scraper de tasas BiBank")
    parser.add_argument("--output-dir", default="data", help="Directorio de salida")
    args = parser.parse_args()

    try:
        html = fetch_page(BIBANK_URL)
        rates = parse_rates(html)
        if not rates:
            print("⚠️ No se encontraron tasas")
            return 1
        save_outputs(rates, args.output_dir)
        print(f"✅ Scraping completado: {len(rates)} tasas")
        for r in rates:
            print(f"  - {r['plazo']}: TNA={r['tna']}% TEA={r['tea']}% (Vigencia: {r['vigencia']})")
    except Exception as e:
        print(f"Error durante el scraping: {e}")
        import traceback
        traceback.print_exc()
        return 1
    return 0


if __name__ == "__main__":
    exit(main())
