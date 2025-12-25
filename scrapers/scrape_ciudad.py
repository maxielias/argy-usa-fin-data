"""
Scraper Banco Ciudad - Tasas Pasivas Plazo Fijo

Extrae tasas de plazo fijo del PDF publicado por Banco Ciudad.

Uso:
  .venv\Scripts\python.exe scrape_ciudad.py --to-json-dir

Parámetros:
  --to-json-dir      Guardar en data/json/ también
  --out-json         Ruta archivo JSON (default: data/ciudad_rates.json)
  --out-csv          Ruta archivo CSV (default: data/csv/ciudad_rates.csv)
"""
import re
import json
import csv
import requests
from pathlib import Path
from datetime import datetime
import PyPDF2


URL_BASE = "https://www.bancociudad.com.ar/institucional/institucional/Normativa/Tasas%20y%20comisiones#?tab=1"
URL_PDF = "https://www.bancociudad.com.ar/cms/archivo/institucional/menu/institucional/Normativa/Tasas%20y%20comisiones/solapasPersonalizadas/OTRAS%20TASAS%20Y%20COMISIONES/archivos/TasasPasivas.pdf"


def download_pdf(url, output_path):
    """Descarga el PDF de tasas."""
    print(f"[*] Descargando PDF desde {url[:80]}...")
    response = requests.get(url, timeout=30)
    response.raise_for_status()
    
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, 'wb') as f:
        f.write(response.content)
    print(f"[+] PDF guardado en {output_path}")


def extract_text_from_pdf(pdf_path):
    """Extrae texto completo del PDF."""
    print(f"[*] Extrayendo texto del PDF...")
    with open(pdf_path, 'rb') as f:
        reader = PyPDF2.PdfReader(f)
        text = ""
        for page in reader.pages:
            text += page.extract_text() + "\n"
    print(f"[+] Extraídos {len(text)} caracteres")
    return text


def parse_plazo_fijo_rates(text):
    """Extrae tasas de plazo fijo del texto."""
    results = []
    
    # Buscar sección "3.1.1 Operaciones por Medios Electrónicos"
    # Patrón: "- 30 a 44 días 1,8082% 22,00% 24,36% 05/12/2025"
    pattern = r'-\s+(\d+)\s+a\s+(\d+)\s+días?\s+[\d,]+%\s+([\d,]+)%\s+([\d,]+)%\s+([\d/]+)'
    
    matches = re.finditer(pattern, text)
    
    for match in matches:
        plazo_min = int(match.group(1))
        plazo_max = int(match.group(2))
        tna = float(match.group(3).replace(',', '.'))
        tea = float(match.group(4).replace(',', '.'))
        vigencia = match.group(5)
        
        # Usar punto medio del rango de plazo
        plazo_promedio = (plazo_min + plazo_max) // 2
        
        results.append({
            'plazo': f"{plazo_min}-{plazo_max} días",
            'plazo_min': plazo_min,
            'plazo_max': plazo_max,
            'plazo_promedio': plazo_promedio,
            'tna': tna,
            'tea': tea,
            'moneda': 'PESOS',
            'tipo': 'Medios Electrónicos',
            'vigencia': vigencia,
            'monto': None,
            'cliente': 'GENERAL',
            'importe': None,
            'intereses': None,
            'source_snippet': match.group(0)
        })
    
    print(f"[+] Extraídas {len(results)} tasas de plazo fijo")
    return results


def scrape_ciudad_rates():
    """Función principal de scraping."""
    pdf_path = Path("data/ciudad_tasas.pdf")
    
    # Descargar PDF
    download_pdf(URL_PDF, pdf_path)
    
    # Extraer texto
    text = extract_text_from_pdf(pdf_path)
    
    # Parsear tasas
    rates = parse_plazo_fijo_rates(text)
    
    return rates


def save_outputs(results, out_json=None, out_csv=None, to_json_dir=False):
    """Guarda resultados en JSON y CSV."""
    p = Path('data')
    p.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().isoformat()
    
    norm = {
        'timestamp': timestamp,
        'url': URL_BASE,
        'banco': 'CIUDAD',
        'source_url': URL_PDF,
        'currencies': {
            'PESOS': results
        }
    }

    if out_json:
        Path(out_json).parent.mkdir(parents=True, exist_ok=True)
        with open(out_json, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        print(f"[+] Guardado JSON en {out_json}")

    if to_json_dir:
        json_dir = Path('data/json')
        json_dir.mkdir(parents=True, exist_ok=True)
        json_file = json_dir / 'ciudad_rates_normalized.json'
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump(norm, f, indent=2, ensure_ascii=False)
        print(f"[+] Guardado JSON canónico en {json_file}")

    if out_csv:
        Path(out_csv).parent.mkdir(parents=True, exist_ok=True)
        with open(out_csv, 'w', newline='', encoding='utf-8') as f:
            if results:
                writer = csv.DictWriter(f, fieldnames=results[0].keys())
                writer.writeheader()
                writer.writerows(results)
        print(f"[+] Guardado CSV en {out_csv}")


def main():
    """Función principal."""
    import argparse
    parser = argparse.ArgumentParser(description='Scraper Banco Ciudad Tasas Pasivas')
    parser.add_argument('--out-json', default=None, help='Archivo JSON de salida')
    parser.add_argument('--out-csv', default=None, help='Archivo CSV de salida')
    parser.add_argument('--to-json-dir', action='store_true', help='Guardar también JSON normalizado')
    
    args = parser.parse_args()
    
    # Scraping
    results = scrape_ciudad_rates()
    
    # Guardar
    out_json = args.out_json or 'data/ciudad_rates.json'
    out_csv = args.out_csv or 'data/csv/ciudad_rates.csv'
    
    save_outputs(results, out_json=out_json, out_csv=out_csv, to_json_dir=args.to_json_dir)
    
    # Mostrar resumen
    print(f"\n[*] Resumen de tasas capturadas:")
    for rate in results:
        print(f"  {rate['plazo']:20s} TNA: {rate['tna']:5.2f}%  TEA: {rate['tea']:5.2f}%")


if __name__ == '__main__':
    main()
