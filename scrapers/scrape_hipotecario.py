"""
Scraper para tasas de plazo fijo del Banco Hipotecario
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

# URLs del Banco Hipotecario
HIPOTECARIO_URL = "https://www.hipotecario.com.ar/personas/inversiones/plazo-fijo/"
HIPOTECARIO_PDF_URL = "https://www.hipotecario.com.ar/media/tasas_plazo_fijo.pdf?v=f2cb9c1d-121d-4b46-a764-80d5db4e4aff"

def download_pdf(url, output_path):
    """Descarga el PDF del Banco Hipotecario"""
    print(f"Descargando PDF de {url}")
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }
    response = requests.get(url, headers=headers, timeout=30, verify=False)
    response.raise_for_status()
    
    # Guardar PDF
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
    
    Extrae solo la primera tabla que corresponde a PESOS
    Las tablas posteriores son para dólares y otras monedas
    """
    rates = []
    
    # El PDF tiene varias tablas. Solo extraemos la primera (PESOS)
    # La primera tabla tiene tasas altas (39-50%), luego hay tablas con tasas bajas (1-10%)
    # Cada línea tiene múltiples parejas TNA/TEA (para diferentes montos/categorías)
    # Solo tomamos la primera pareja de cada línea
    
    print("\nBuscando tasas en la primera tabla (PESOS)...")
    found_rates = {}  # Usar dict para evitar duplicados
    
    # Procesar línea por línea
    lines = text.split('\n')
    
    for line in lines:
        # Buscar patrón: rango-días (puede tener espacios) seguido de TNA% TEA%
        # Maneja: "30-44", "120- 149", "más de 729"
        match = re.match(r'(\d+)-\s*(\d+)\s+([0-9,]+)%\s+([0-9,]+)%', line.strip())
        
        if match:
            plazo_min = int(match.group(1))
            plazo_max = int(match.group(2))
            
            tna_str = match.group(3).replace(',', '.')
            tea_str = match.group(4).replace(',', '.')
            
            tna = float(tna_str)
            tea = float(tea_str)
            
            # Primera tabla tiene tasas > 30%
            if tna > 30:
                plazo_promedio = (plazo_min + plazo_max) // 2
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
                        'vigencia': datetime.now().strftime('%d/%m/%Y')
                    }
                    print(f"  Encontrada: {plazo_min}-{plazo_max} días - TNA: {tna}% TEA: {tea}%")
            elif found_rates and tna < 30:
                # Si ya encontramos tasas altas y ahora vemos tasas bajas, paramos (cambio de tabla)
                break
    
    # Convertir dict a lista y ordenar
    rates = list(found_rates.values())
    rates.sort(key=lambda x: x['plazo_min'])
    
    return rates

def save_to_json(rates, output_dir='data'):
    """Guarda las tasas en formato JSON"""
    output_dir = Path(output_dir)
    output_dir.mkdir(exist_ok=True)
    
    # Formato básico
    basic_output = {
        'timestamp': datetime.now().isoformat(),
        'banco': 'HIPOTECARIO',
        'source_url': HIPOTECARIO_PDF_URL,
        'rates': rates
    }
    
    basic_file = output_dir / 'hipotecario_rates.json'
    with open(basic_file, 'w', encoding='utf-8') as f:
        json.dump(basic_output, f, indent=2, ensure_ascii=False)
    print(f"\nGuardado formato básico: {basic_file}")
    
    # Formato normalizado (compatible con otros scrapers)
    json_dir = output_dir / 'json'
    json_dir.mkdir(exist_ok=True)
    
    normalized_output = {
        'timestamp': datetime.now().isoformat(),
        'url': HIPOTECARIO_URL,
        'banco': 'HIPOTECARIO',
        'source_type': 'pdf',
        'source_url': HIPOTECARIO_PDF_URL,
        'currencies': {
            'PESOS': rates
        }
    }
    
    normalized_file = json_dir / 'hipotecario_rates_normalized.json'
    with open(normalized_file, 'w', encoding='utf-8') as f:
        json.dump(normalized_output, f, indent=2, ensure_ascii=False)
    print(f"Guardado formato normalizado: {normalized_file}")
    
    return basic_file, normalized_file

def save_to_csv(rates, output_dir='data'):
    """Guarda las tasas en formato CSV"""
    csv_dir = Path(output_dir) / 'csv'
    csv_dir.mkdir(parents=True, exist_ok=True)
    
    csv_file = csv_dir / 'hipotecario_rates.csv'
    
    if rates:
        fieldnames = ['plazo', 'plazo_min', 'plazo_max', 'plazo_promedio', 'tna', 'tea', 'moneda', 'tipo', 'vigencia']
        
        with open(csv_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rates)
    
    print(f"Guardado CSV: {csv_file}")
    return csv_file

def main():
    parser = argparse.ArgumentParser(description='Scraper de tasas de plazo fijo del Banco Hipotecario')
    parser.add_argument('--output-dir', default='data', help='Directorio de salida (default: data)')
    parser.add_argument('--to-json-dir', action='store_true', help='Guardar en data/json/ y data/csv/')
    args = parser.parse_args()
    
    try:
        output_dir = args.output_dir
        pdf_path = Path(output_dir) / 'hipotecario_tasas.pdf'
        
        # Descargar PDF
        download_pdf(HIPOTECARIO_PDF_URL, pdf_path)
        
        # Extraer texto
        text = extract_text_from_pdf(pdf_path)
        
        # Parsear tasas
        rates = parse_plazo_fijo_rates(text)
        
        if not rates:
            print("\n⚠️ No se encontraron tasas con los patrones automáticos")
            print("Mostrando primeras líneas del texto extraído para análisis manual:")
            print("-" * 60)
            print(text[:1000])
            print("-" * 60)
            return
        
        # Guardar resultados
        save_to_json(rates, output_dir)
        save_to_csv(rates, output_dir)
        
        print(f"\n✅ Scraping completado exitosamente")
        print(f"Total de tasas extraídas: {len(rates)}")
        
        # Mostrar resumen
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
