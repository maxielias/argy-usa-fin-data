"""
Scraper para tasas de plazo fijo de Crédito Regional
Extrae tasas desde tabla HTML de la página de comisiones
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

try:
    from playwright.sync_api import sync_playwright
    HAS_PLAYWRIGHT = True
except ImportError:
    HAS_PLAYWRIGHT = False

# Desactivar advertencias de SSL
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# URL de Crédito Regional
CREDITOREGIONAL_URL = "https://www.creditoregional.com.ar/CRInstitucional/comisiones-gastos-tasas#content5-ks"

def fetch_page(url):
    """Descarga la página HTML usando Playwright si está disponible, sino requests"""
    print(f"Descargando página: {url}")
    
    if HAS_PLAYWRIGHT:
        print("Usando Playwright para renderizar JavaScript...")
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                page = browser.new_page()
                page.goto(url, wait_until="networkidle", timeout=60000)
                # Esperar a que se carguen las tablas
                page.wait_for_selector('table.table', timeout=30000)
                html_content = page.content()
                browser.close()
                print(f"Página descargada con Playwright: {len(html_content)} caracteres")
                return html_content
        except Exception as e:
            print(f"Error con Playwright: {e}. Intentando con requests...")
    
    # Fallback a requests
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }
    response = requests.get(url, headers=headers, timeout=30, verify=False)
    response.raise_for_status()
    response.encoding = 'utf-8'
    print(f"Página descargada con requests: {len(response.text)} caracteres")
    return response.text

def parse_rates(html_content):
    """Parsea las tasas de plazo fijo del HTML"""
    soup = BeautifulSoup(html_content, 'html.parser')
    rates = []
    vigencia = None
    
    # Debug: ver todas las tablas encontradas
    all_tables = soup.find_all('table')
    print(f"\nEncontradas {len(all_tables)} tablas en total")
    
    # Buscar todas las tablas con clase 'table'
    tables = soup.find_all('table', class_='table')
    print(f"Tablas con clase 'table': {len(tables)}")
    
    for idx, table in enumerate(tables):
        print(f"  Tabla {idx}: {table.get('class', [])}")
        
        # Buscar filas de tasas (con cualquier patrón)
        rows = table.find_all('tr', class_=re.compile('table-plazo-fijo'))
        print(f"    Filas de plazo fijo encontradas: {len(rows)}")
        
        if not rows:
            continue
        
        print("Encontrada tabla de Plazo Fijo")
        
        # Extraer vigencia del footer
        footer_rows = table.find_all('tr', class_='plazo-fijo-footer')
        if footer_rows:
            for footer_row in footer_rows:
                cells = footer_row.find_all('td')
                if cells and 'plazo-fijo-footer-cell' in str(cells[-1]):
                    vigencia = cells[-1].get_text(strip=True)
                    print(f"Vigencia encontrada: {vigencia}")
        
        # Parsear filas de datos (excluyendo headers y footers)
        rows = table.find_all('tr', class_='table-plazo-fijo')
        print(f"Encontradas {len(rows)} filas de tasas")
        
        found_rates = {}  # dict para evitar duplicados
        
        for row in rows:
            cells = row.find_all('td', class_='cell')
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
                    
                    # Crear clave incluyendo WEB para distinguir "30 días" de "30 días WEB"
                    is_web = 'WEB' in plazo_text
                    rate_key = (plazo_dias, tna, tea, is_web)
                    
                    if rate_key not in found_rates:
                        tipo = "Plazo Fijo WEB" if is_web else "Plazo Fijo"
                        rate_entry = {
                            'plazo': f"{plazo_dias} días" + (" WEB" if is_web else ""),
                            'plazo_min': plazo_dias,
                            'plazo_max': plazo_dias,
                            'plazo_promedio': plazo_dias,
                            'tna': tna,
                            'tea': tea,
                            'moneda': 'PESOS',
                            'tipo': tipo,
                            'vigencia': vigencia or datetime.now().strftime('%d/%m/%Y')
                        }
                        
                        found_rates[rate_key] = rate_entry
                        print(f"  - {plazo_dias} días{' WEB' if is_web else ''}: TNA={tna}% TEA={tea}%")
        
        rates.extend(list(found_rates.values()))
    
    rates.sort(key=lambda x: x['plazo_min'])
    print(f"\n✅ Total tasas extraídas: {len(rates)}")
    
    return rates

def save_to_json(rates, output_dir='data'):
    """Guarda las tasas en formato JSON"""
    output_dir = Path(output_dir)
    output_dir.mkdir(exist_ok=True)
    
    # Formato básico
    basic_output = {
        'timestamp': datetime.now().isoformat(),
        'banco': 'CREDITOREGIONAL',
        'source_url': CREDITOREGIONAL_URL,
        'rates': rates
    }
    
    basic_file = output_dir / 'creditoregional_rates.json'
    with open(basic_file, 'w', encoding='utf-8') as f:
        json.dump(basic_output, f, indent=2, ensure_ascii=False)
    print(f"\nGuardado formato básico: {basic_file}")
    
    # Formato normalizado (compatible con otros scrapers)
    json_dir = output_dir / 'json'
    json_dir.mkdir(exist_ok=True)
    
    normalized_output = {
        'timestamp': datetime.now().isoformat(),
        'url': CREDITOREGIONAL_URL,
        'banco': 'CREDITOREGIONAL',
        'source_type': 'html_table',
        'source_url': CREDITOREGIONAL_URL,
        'currencies': {
            'PESOS': rates
        }
    }
    
    normalized_file = json_dir / 'creditoregional_rates_normalized.json'
    with open(normalized_file, 'w', encoding='utf-8') as f:
        json.dump(normalized_output, f, indent=2, ensure_ascii=False)
    print(f"Guardado formato normalizado: {normalized_file}")
    
    return basic_file, normalized_file

def save_to_csv(rates, output_dir='data'):
    """Guarda las tasas en formato CSV"""
    csv_dir = Path(output_dir) / 'csv'
    csv_dir.mkdir(parents=True, exist_ok=True)
    
    csv_file = csv_dir / 'creditoregional_rates.csv'
    
    if rates:
        fieldnames = ['plazo', 'plazo_min', 'plazo_max', 'plazo_promedio', 'tna', 'tea', 'moneda', 'tipo', 'vigencia']
        
        with open(csv_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rates)
    
    print(f"Guardado CSV: {csv_file}")
    return csv_file

def main():
    parser = argparse.ArgumentParser(description='Scraper de tasas de plazo fijo de Crédito Regional')
    parser.add_argument('--output-dir', default='data', help='Directorio de salida (default: data)')
    parser.add_argument('--to-json-dir', action='store_true', help='Guardar en data/json/ y data/csv/')
    args = parser.parse_args()
    
    try:
        # Descargar página
        html_content = fetch_page(CREDITOREGIONAL_URL)
        
        # Parsear tasas
        rates = parse_rates(html_content)
        
        if not rates:
            print("\n⚠️ No se encontraron tasas")
            return
        
        # Guardar resultados
        output_dir = args.output_dir
        save_to_json(rates, output_dir)
        save_to_csv(rates, output_dir)
        
        print(f"\n✅ Scraping completado exitosamente")
        print(f"Total tasas extraídas: {len(rates)}")
        
        # Mostrar resumen
        if rates:
            print("\nResumen de tasas:")
            for rate in rates:
                print(f"  - {rate['plazo']}: TNA={rate['tna']}% TEA={rate['tea']}% (Vigencia: {rate['vigencia']})")
        
    except Exception as e:
        print(f"❌ Error durante el scraping: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0

if __name__ == '__main__':
    exit(main())
