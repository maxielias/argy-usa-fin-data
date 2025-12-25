"""
Scraper para tasas de plazo fijo de Brubank desde imagen PNG.
Descarga la imagen y aplica OCR para extraer plazos, TNA y TEA.
"""

import requests
import json
import csv
import re
from pathlib import Path
from datetime import datetime
import argparse
import urllib3

# OCR
try:
    from PIL import Image
    import pytesseract
    HAS_TESSERACT = True
except Exception:
    HAS_TESSERACT = False

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

ARTICLE_URL = "https://help.brubank.com/es/articles/6569889-cuales-son-las-tasas-de-interes"
IMAGE_URL = "https://downloads.intercomcdn.com/i/o/tizf6wzy/1838739406/aa77ba9e481080df4a315146b226/tasa+pf+%281%29.png?expires=1765480500&signature=b78797446b8dc711ce2937672d78c6b597e7c8c83b62038d3ae34904d04a5f8d&req=dSgkHs59lIVfX%2FMW1HO4zbIEX9M3erUTpL17G5ABG1RWJGthyPDXEQg1ffW8%0Aeo2rGsdgwxlbq9rAcWY%3D%0A"


def download_image(url: str, out_path: Path) -> Path:
    print(f"Descargando imagen: {url}")
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    resp = requests.get(url, headers=headers, timeout=60, verify=False)
    resp.raise_for_status()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(resp.content)
    print(f"Imagen guardada: {out_path}")
    return out_path


def ocr_image(img_path: Path) -> str:
    if not HAS_TESSERACT:
        raise RuntimeError("pytesseract/Pillow no disponibles en el entorno.")
    print(f"Aplicando OCR sobre: {img_path}")
    img = Image.open(img_path)
    # Mejoras simples: convertir a escala de grises
    img = img.convert("L")
    text = pytesseract.image_to_string(img, lang="spa")
    print(f"Texto OCR extraido: {len(text)} caracteres")
    return text


def parse_rates_from_text(text: str):
    """Parsea líneas con patrón: '30 días 23,00% TNA / 25,59% TEA'"""
    rates = []
    # Normalizar espacios
    lines = [re.sub(r"\s+", " ", l.strip()) for l in text.splitlines()]

    pattern = re.compile(r"(\d+)\s*d[ií]as\s*([0-9.,]+)%\s*(?:TNA)?\s*/\s*([0-9.,]+)%\s*(?:TEA)?", re.IGNORECASE)

    for line in lines:
        m = pattern.search(line)
        if m:
            plazo = int(m.group(1))
            tna = float(m.group(2).replace(",", "."))
            tea = float(m.group(3).replace(",", "."))
            rate = {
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
            rates.append(rate)
            print(f"  - {plazo} dias: TNA={tna}% TEA={tea}%")

    # Dedup por plazo
    dedup = {}
    for r in rates:
        key = r["plazo_min"]
        if key not in dedup:
            dedup[key] = r
    final = list(dedup.values())
    final.sort(key=lambda x: x["plazo_min"])
    print(f"Total tasas extraidas: {len(final)}")
    return final


def save_outputs(rates, output_dir="data"):
    out_dir = Path(output_dir)
    out_dir.mkdir(exist_ok=True)

    basic = {
        "timestamp": datetime.now().isoformat(),
        "banco": "BRUBANK",
        "source_url": ARTICLE_URL,
        "image_url": IMAGE_URL,
        "rates": rates,
    }
    basic_file = out_dir / "brubank_rates.json"
    basic_file.write_text(json.dumps(basic, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Guardado formato basico: {basic_file}")

    json_dir = out_dir / "json"
    json_dir.mkdir(exist_ok=True)
    normalized = {
        "timestamp": datetime.now().isoformat(),
        "url": ARTICLE_URL,
        "banco": "BRUBANK",
        "source_type": "image_ocr",
        "source_url": IMAGE_URL,
        "currencies": {"PESOS": rates},
    }
    normalized_file = json_dir / "brubank_rates_normalized.json"
    normalized_file.write_text(json.dumps(normalized, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Guardado formato normalizado: {normalized_file}")

    csv_dir = out_dir / "csv"
    csv_dir.mkdir(parents=True, exist_ok=True)
    csv_file = csv_dir / "brubank_rates.csv"
    fields = ["plazo","plazo_min","plazo_max","plazo_promedio","tna","tea","moneda","tipo","vigencia"]
    with csv_file.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        if rates:
            w.writerows(rates)
    print(f"Guardado CSV: {csv_file}")
    return basic_file, normalized_file, csv_file


def main():
    parser = argparse.ArgumentParser(description="Scraper de tasas Brubank desde imagen")
    parser.add_argument("--output-dir", default="data", help="Directorio de salida (default: data)")
    args = parser.parse_args()

    try:
        img_path = download_image(IMAGE_URL, Path(args.output_dir) / "brubank_rates.png")
        if not HAS_TESSERACT:
            print("OCR no disponible en el entorno. Instale Tesseract y pytesseract para extraer automaticamente.")
            print("Sugerencia: choco install tesseract; pip install pillow pytesseract")
            # Guardar imagen para referencia y un CSV vacio con encabezado
            save_outputs([], args.output_dir)
            return 0
        text = ocr_image(img_path)
        rates = parse_rates_from_text(text)
        if not rates:
            print("No se detectaron tasas en el texto OCR. Guardo la imagen para revision.")
            save_outputs([], args.output_dir)
            return 0
        save_outputs(rates, args.output_dir)
        print("Scraping completado exitosamente")
        print(f"Total tasas extraidas: {len(rates)}")
    except Exception as e:
        print(f"Error durante el scraping: {e}")
        import traceback
        traceback.print_exc()
        return 1
    return 0


if __name__ == "__main__":
    exit(main())
