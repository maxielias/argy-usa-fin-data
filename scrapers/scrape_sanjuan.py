"""
Scraper para tasas de plazo fijo de Banco San Juan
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

# URL del PDF
PDF_URL = "https://assets.ctfassets.net/h7wmg0jhythh/xs5LUKF99nO3KZRouvvpB/58354eab9796ea80d84d94e3308fa1ec/BSJ_Comisiones_Web_pasivas_04_12_25.pdf"
BANCO_SANJUAN_URL = "https://www.bancosanjuan.com/comisiones-y-tasas"

def download_pdf(url, output_file='data/sanjuan.pdf'):
    """Descarga el PDF"""
    print(f"Descargando PDF: {url}")
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }
    response = requests.get(url, headers=headers, timeout=30, verify=False)
    response.raise_for_status()
    
    Path(output_file).parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, 'wb') as f:
        f.write(response.content)
    
    print(f"PDF descargado: {output_file}")
    return output_file

def extract_text_from_pdf(pdf_path):
    """Extrae texto del PDF"""
    print(f"Extrayendo texto del PDF: {pdf_path}")
    reader = PdfReader(pdf_path)
    text = ""
    
    for page_num, page in enumerate(reader.pages):
        page_text = page.extract_text()
        text += page_text + "\n"
    
    print(f"Texto extraído: {len(text)} caracteres")
    return text

def parse_plazo_fijo_rates(text):
    """Parsea las tasas de plazo fijo del texto PDF"""
    rates = []
    
    print("\nBuscando tasas de plazo fijo en pesos (personas humanas)...")
    
    # Buscar secciones de plazo fijo
    # El patrón típico en PDFs: "30-59 días 22,50% 24,36%"
    # Buscar líneas con patrón: número-número días, TNA%, TEA%
    
    lines = text.split('\n')
    
    found_rates = {}
    first_tna_seen = None
    
    for i, line in enumerate(lines):
        # Patrón: "30-59 22,50% 24,36%" o "30 - 59 26,00% 29,34%"
        # También: "30-59   22,50   24,36" o variantes
        pattern = r'(\d+)\s*-\s*(\d+)\s+([0-9,]+)%?\s+([0-9,]+)%?'
        match = re.search(pattern, line)
        
        if match:
            plazo_min = int(match.group(1))
            plazo_max = int(match.group(2))
            tna_str = match.group(3).replace(',', '.')
            tea_str = match.group(4).replace(',', '.')
            
            try:
                tna = float(tna_str)
                tea = float(tea_str)
                
                # Validar que sean porcentajes razonables (entre 1% y 99%)
                if 1 <= tna <= 99 and 1 <= tea <= 99:
                    # Usar el mayor TNA visto como indicador de personas humanas
                    # (las tasas altas son para personas humanas, las bajas para otras categorías)
                    if first_tna_seen is None:
                        first_tna_seen = tna
                    
                    rate_key = (plazo_min, plazo_max)
                    
                    # Solo mantener la primera ocurrencia de cada plazo
                    # y solo si el TNA es similar al primero visto (personas humanas)
                    if rate_key not in found_rates and tna >= (first_tna_seen * 0.8):
                        rate_entry = {
                            'plazo': f"{plazo_min}-{plazo_max} días",
                            'plazo_min': plazo_min,
                            'plazo_max': plazo_max,
                            'plazo_promedio': round((plazo_min + plazo_max) / 2),
                            'tna': tna,
                            'tea': tea,
                            'moneda': 'PESOS',
                            'tipo': 'Plazo Fijo',
                            'vigencia': datetime.now().strftime('%d/%m/%Y')
                        }
                        
                        found_rates[rate_key] = rate_entry
                        print(f"  - {plazo_min}-{plazo_max} días: TNA={tna}% TEA={tea}%")
            except ValueError:
                continue
    
    rates = list(found_rates.values())
    rates.sort(key=lambda x: x['plazo_min'])
    
    print(f"\n✅ Total tasas PESOS (personas humanas): {len(rates)}")
    return rates

def save_to_json(rates, output_dir='data'):
    """Guarda las tasas en formato JSON"""
    output_dir = Path(output_dir)
    output_dir.mkdir(exist_ok=True)
    
    # Formato básico
    basic_output = {
        'timestamp': datetime.now().isoformat(),
        'banco': 'SANJUAN',
        'source_url': BANCO_SANJUAN_URL,
        'pdf_url': PDF_URL,
        'rates': rates
    }
    
    basic_file = output_dir / 'sanjuan_rates.json'
    with open(basic_file, 'w', encoding='utf-8') as f:
        json.dump(basic_output, f, indent=2, ensure_ascii=False)
    print(f"\nGuardado formato básico: {basic_file}")
    
    # Formato normalizado (compatible con otros scrapers)
    json_dir = output_dir / 'json'
    json_dir.mkdir(exist_ok=True)
    
    normalized_output = {
        'timestamp': datetime.now().isoformat(),
        'url': BANCO_SANJUAN_URL,
        'banco': 'SANJUAN',
        'source_type': 'pdf',
        'source_url': PDF_URL,
        'currencies': {
            'PESOS': rates
        }
    }
    
    normalized_file = json_dir / 'sanjuan_rates_normalized.json'
    with open(normalized_file, 'w', encoding='utf-8') as f:
        json.dump(normalized_output, f, indent=2, ensure_ascii=False)
    print(f"Guardado formato normalizado: {normalized_file}")
    
    return basic_file, normalized_file

def save_to_csv(rates, output_dir='data'):
    """Guarda las tasas en formato CSV"""
    csv_dir = Path(output_dir) / 'csv'
    csv_dir.mkdir(parents=True, exist_ok=True)
    
    csv_file = csv_dir / 'sanjuan_rates.csv'
    
    if rates:
        fieldnames = ['plazo', 'plazo_min', 'plazo_max', 'plazo_promedio', 'tna', 'tea', 'moneda', 'tipo', 'vigencia']
        
        with open(csv_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rates)
    
    print(f"Guardado CSV: {csv_file}")
    return csv_file

def main():
    parser = argparse.ArgumentParser(description='Scraper de tasas de plazo fijo de Banco San Juan')
    parser.add_argument('--output-dir', default='data', help='Directorio de salida (default: data)')
    parser.add_argument('--to-json-dir', action='store_true', help='Guardar en data/json/ y data/csv/')
    args = parser.parse_args()
    
    try:
        # Descargar PDF
        pdf_file = download_pdf(PDF_URL)
        
        # Extraer texto
        text = extract_text_from_pdf(pdf_file)
        
        # Parsear tasas
        rates = parse_plazo_fijo_rates(text)
        
        if not rates:
            print("\n⚠️ No se encontraron tasas")
            # Mostrar primeras líneas del texto para debugging
            print("\nPrimeras 2000 caracteres del PDF:")
            print(text[:2000])
            return
        
        # Guardar resultados
        output_dir = args.output_dir
        save_to_json(rates, output_dir)
        save_to_csv(rates, output_dir)
        
        print(f"\n✅ Scraping completado exitosamente")
        print(f"Total tasas PESOS extraídas: {len(rates)}")
        
        # Mostrar resumen
        if rates:
            print("\nResumen de tasas:")
            for rate in rates:
                print(f"  - {rate['plazo']}: TNA={rate['tna']}% TEA={rate['tea']}%")
        
    except Exception as e:
        print(f"Error durante el scraping: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0

if __name__ == '__main__':
    exit(main())
