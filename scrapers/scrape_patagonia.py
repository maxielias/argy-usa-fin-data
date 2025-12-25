"""
Scraper para tasas de plazo fijo del Banco Patagonia
Descarga el PDF de tasas y extrae TNA/TEA para diferentes plazos
"""

import requests
from pathlib import Path
import json
import csv
import re
from datetime import datetime
import argparse

try:
    from PyPDF2 import PdfReader
except ImportError:
    from PyPDF2 import PdfFileReader as PdfReader

# URLs del Banco Patagonia
PATAGONIA_URL = "https://www.bancopatagonia.com.ar/personas/inversiones/plazo-fijo.php"
PATAGONIA_PDF_URL = "https://www.bancopatagonia.com.ar/personas/inversiones/docs/Tasas_Plazo_Fijo.pdf"

def download_pdf(url, output_path):
    """Descarga el PDF del Banco Patagonia"""
    print(f"Descargando PDF de {url}")
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }
    response = requests.get(url, headers=headers, timeout=30, verify=False)
    response.raise_for_status()
    
    with open(output_path, 'wb') as f:
        f.write(response.content)
    
    file_size = Path(output_path).stat().st_size
    print(f"PDF descargado: {file_size:,} bytes")
    return output_path

def extract_text_from_pdf(pdf_path):
    """Extrae texto del PDF usando PyPDF2"""
    print(f"Extrayendo texto del PDF: {pdf_path}")
    reader = PdfReader(pdf_path)
    text = ""
    
    for page_num, page in enumerate(reader.pages, 1):
        page_text = page.extract_text()
        print(f"  Página {page_num}: {len(page_text)} caracteres")
        text += page_text + "\n"
    
    print(f"Total de texto extraído: {len(text)} caracteres")
    return text

def parse_plazo_fijo_rates(text):
    """Parsea las tasas de plazo fijo del texto extraído
    
    Extrae solo tasas únicas por plazo de la primera tabla (PESOS)
    """
    rates = []
    pattern = r'(\d+)-(\d+)\s+([0-9,]+)%\s+([0-9,]+)%'
    
    print("\nBuscando tasas en tabla de PESOS...")
    found_rates = {}
    
    for match in re.finditer(pattern, text):
        plazo_min = int(match.group(1))
        plazo_max = int(match.group(2))
        
        tna_str = match.group(3).replace(',', '.')
        tea_str = match.group(4).replace(',', '.')
        
        tna = float(tna_str)
        tea = float(tea_str)
        plazo_promedio = (plazo_min + plazo_max) // 2
        
        # Solo mantener la primera ocurrencia de cada plazo
        rate_key = (plazo_min, plazo_max)
        
        if rate_key not in found_rates:
            found_rates[rate_key] = {
                'plazo': f"{plazo_min}-{plazo_max} días",
                'plazo_min': plazo_min,
                'plazo_max': plazo_max,
                'plazo_promedio': plazo_promedio,
                'tna': tna,
                'tea': tea,
                'moneda': 'PESOS',
                'tipo': 'Plazo Fijo',
                'vigencia': '05/12/2025'
            }
            print(f"  Encontrada: {plazo_min}-{plazo_max} días - TNA: {tna}% TEA: {tea}%")
    
    rates = list(found_rates.values())
    rates.sort(key=lambda x: x['plazo_min'])
    return rates

def save_to_json(rates, output_dir='data'):
    """Guarda las tasas en formato JSON"""
    output_dir = Path(output_dir)
    output_dir.mkdir(exist_ok=True)
    
    basic_output = {
        'timestamp': datetime.now().isoformat(),
        'banco': 'PATAGONIA',
        'source_url': PATAGONIA_PDF_URL,
        'rates': rates
    }
    
    basic_file = output_dir / 'patagonia_rates.json'
    with open(basic_file, 'w', encoding='utf-8') as f:
        json.dump(basic_output, f, indent=2, ensure_ascii=False)
    print(f"\nGuardado formato básico: {basic_file}")
    
    json_dir = output_dir / 'json'
    json_dir.mkdir(exist_ok=True)
    
    normalized_output = {
        'timestamp': datetime.now().isoformat(),
        'url': PATAGONIA_URL,
        'banco': 'PATAGONIA',
        'source_type': 'pdf',
        'source_url': PATAGONIA_PDF_URL,
        'currencies': {
            'PESOS': rates
        }
    }
    
    normalized_file = json_dir / 'patagonia_rates_normalized.json'
    with open(normalized_file, 'w', encoding='utf-8') as f:
        json.dump(normalized_output, f, indent=2, ensure_ascii=False)
    print(f"Guardado formato normalizado: {normalized_file}")
    
    return basic_file, normalized_file

def save_to_csv(rates, output_dir='data'):
    """Guarda las tasas en formato CSV"""
    csv_dir = Path(output_dir) / 'csv'
    csv_dir.mkdir(parents=True, exist_ok=True)
    
    csv_file = csv_dir / 'patagonia_rates.csv'
    
    if rates:
        fieldnames = ['plazo', 'plazo_min', 'plazo_max', 'plazo_promedio', 'tna', 'tea', 'moneda', 'tipo', 'vigencia']
        with open(csv_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rates)
    
    print(f"Guardado CSV: {csv_file}")
    return csv_file

def main():
    parser = argparse.ArgumentParser(description='Scraper de tasas de plazo fijo del Banco Patagonia')
    parser.add_argument('--output-dir', default='data', help='Directorio de salida (default: data)')
    parser.add_argument('--to-json-dir', action='store_true', help='Guardar en data/json/ y data/csv/')
    args = parser.parse_args()
    
    try:
        output_dir = args.output_dir
        pdf_path = Path(output_dir) / 'patagonia_tasas.pdf'
        
        download_pdf(PATAGONIA_PDF_URL, pdf_path)
        text = extract_text_from_pdf(pdf_path)
        rates = parse_plazo_fijo_rates(text)
        
        if not rates:
            print("\n⚠️ No se encontraron tasas")
            return
        
        save_to_json(rates, output_dir)
        save_to_csv(rates, output_dir)
        
        print(f"\n✅ Scraping completado exitosamente")
        print(f"Total de tasas extraídas: {len(rates)}")
        
        if rates:
            print("\nResumen de tasas:")
            for rate in rates[:5]:
                print(f"  - {rate['plazo']}: TNA={rate['tna']}% TEA={rate['tea']}%")
            if len(rates) > 5:
                print(f"  ... y {len(rates) - 5} más")
        
    except Exception as e:
        print(f"❌ Error durante el scraping: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0

if __name__ == '__main__':
    exit(main())
