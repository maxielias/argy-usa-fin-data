"""
Scraper para tasas de plazo fijo del Banco Comafi
Extrae tasas desde HTML de la página de cargos y comisiones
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

# URL de Banco Comafi
COMAFI_URL = "https://www.comafi.com.ar/571-Cargos-y-Comisiones.note.aspx"

def fetch_comafi_page(url):
    """Descarga la página HTML de Comafi"""
    print(f"Descargando página de Comafi: {url}")
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }
    response = requests.get(url, headers=headers, timeout=30, verify=False)
    response.raise_for_status()
    response.encoding = 'utf-8'
    print(f"Página descargada: {len(response.text)} caracteres")
    return response.text

def parse_comafi_rates(html_content):
    """Parsea las tasas de plazo fijo del HTML"""
    soup = BeautifulSoup(html_content, 'html.parser')
    rates_pesos = []
    rates_dolares = []
    
    # Buscar h5 que contengan "Plazo Fijo"
    all_h5 = soup.find_all('h5')
    print(f"\nEncontrados {len(all_h5)} títulos h5")
    
    # Buscar las secciones de Plazo Fijo en Pizarra (solo pesos)
    for h5 in all_h5:
        text = h5.get_text(strip=True)
        
        # Solo procesar "Plazo Fijo en pesos - Pizarra" para evitar duplicados
        # (Pizarra y Online Banking tienen las mismas tasas)
        if 'Plazo Fijo en pesos - Pizarra' not in text:
            continue
        
        print(f"\nProcesando: {text}")
        
        # Buscar la tabla siguiente al h5
        table = h5.find_next('table')
        if not table:
            print("  ⚠️ No se encontró tabla")
            continue
        
        # Parsear filas de la tabla
        rows = table.find_all('tr')
        for row in rows[1:]:  # Saltar encabezado
            cells = row.find_all('td')
            if len(cells) >= 3:
                plazo_text = cells[0].get_text(strip=True)
                tna_text = cells[1].get_text(strip=True)
                tea_text = cells[2].get_text(strip=True)
                
                # Extraer número de días
                plazo_match = re.search(r'(\d+)', plazo_text)
                if not plazo_match:
                    continue
                
                plazo_dias = int(plazo_match.group(1))
                
                # Extraer porcentajes
                tna_match = re.search(r'([0-9,]+)%', tna_text)
                tea_match = re.search(r'([0-9,]+)%', tea_text)
                
                if tna_match and tea_match:
                    tna = float(tna_match.group(1).replace(',', '.'))
                    tea = float(tea_match.group(1).replace(',', '.'))
                    
                    rate_entry = {
                        'plazo': f"{plazo_dias} días",
                        'plazo_min': plazo_dias,
                        'plazo_max': plazo_dias,
                        'plazo_promedio': plazo_dias,
                        'tna': tna,
                        'tea': tea,
                        'moneda': 'PESOS',
                        'tipo': 'Pizarra',
                        'vigencia': datetime.now().strftime('%d/%m/%Y')
                    }
                    
                    rates_pesos.append(rate_entry)
                    print(f"  - {plazo_dias} días: TNA={tna}% TEA={tea}%")
    
    rates_pesos.sort(key=lambda x: x['plazo_min'])
    print(f"\n✅ Total tasas PESOS: {len(rates_pesos)}")
    
    return rates_pesos

def save_to_json(rates_pesos, output_dir='data'):
    """Guarda las tasas en formato JSON"""
    output_dir = Path(output_dir)
    output_dir.mkdir(exist_ok=True)
    
    # Formato básico
    basic_output = {
        'timestamp': datetime.now().isoformat(),
        'banco': 'COMAFI',
        'source_url': COMAFI_URL,
        'rates': rates_pesos
    }
    
    basic_file = output_dir / 'comafi_rates.json'
    with open(basic_file, 'w', encoding='utf-8') as f:
        json.dump(basic_output, f, indent=2, ensure_ascii=False)
    print(f"\nGuardado formato básico: {basic_file}")
    
    # Formato normalizado (compatible con otros scrapers)
    json_dir = output_dir / 'json'
    json_dir.mkdir(exist_ok=True)
    
    normalized_output = {
        'timestamp': datetime.now().isoformat(),
        'url': COMAFI_URL,
        'banco': 'COMAFI',
        'source_type': 'html_table',
        'source_url': COMAFI_URL,
        'currencies': {
            'PESOS': rates_pesos
        }
    }
    
    normalized_file = json_dir / 'comafi_rates_normalized.json'
    with open(normalized_file, 'w', encoding='utf-8') as f:
        json.dump(normalized_output, f, indent=2, ensure_ascii=False)
    print(f"Guardado formato normalizado: {normalized_file}")
    
    return basic_file, normalized_file

def save_to_csv(rates_pesos, output_dir='data'):
    """Guarda las tasas en formato CSV"""
    csv_dir = Path(output_dir) / 'csv'
    csv_dir.mkdir(parents=True, exist_ok=True)
    
    csv_file = csv_dir / 'comafi_rates.csv'
    
    if rates_pesos:
        fieldnames = ['plazo', 'plazo_min', 'plazo_max', 'plazo_promedio', 'tna', 'tea', 'moneda', 'tipo', 'vigencia']
        
        with open(csv_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rates_pesos)
    
    print(f"Guardado CSV: {csv_file}")
    return csv_file

def main():
    parser = argparse.ArgumentParser(description='Scraper de tasas de plazo fijo del Banco Comafi')
    parser.add_argument('--output-dir', default='data', help='Directorio de salida (default: data)')
    parser.add_argument('--to-json-dir', action='store_true', help='Guardar en data/json/ y data/csv/')
    args = parser.parse_args()
    
    try:
        # Descargar página
        html_content = fetch_comafi_page(COMAFI_URL)
        
        # Parsear tasas
        rates_pesos = parse_comafi_rates(html_content)
        
        if not rates_pesos:
            print("\n⚠️ No se encontraron tasas")
            return
        
        # Guardar resultados
        output_dir = args.output_dir
        save_to_json(rates_pesos, output_dir)
        save_to_csv(rates_pesos, output_dir)
        
        print(f"\n✅ Scraping completado exitosamente")
        print(f"Total tasas PESOS: {len(rates_pesos)}")
        
        # Mostrar resumen
        if rates_pesos:
            print("\nResumen tasas PESOS:")
            for rate in rates_pesos:
                print(f"  - {rate['plazo']}: TNA={rate['tna']}% TEA={rate['tea']}%")
        
    except Exception as e:
        print(f"❌ Error durante el scraping: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0

if __name__ == '__main__':
    exit(main())
