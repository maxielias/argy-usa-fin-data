"""
Scraper para tasas de plazo fijo de Banco Chubut
Extrae tasas desde tabla HTML expandiendo acordeón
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

# URL de Banco Chubut
BANCOCHUBUT_URL = "https://www.bancochubut.com.ar/webinstitucional/personas/inversiones/inversionesbch/plazo_fijo"

def fetch_page_with_playwright(url):
    """Descarga la página HTML usando Playwright y expande el acordeón"""
    print(f"Descargando página: {url}")
    print("Usando Playwright para renderizar JavaScript...")
    
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(url, wait_until="networkidle", timeout=60000)
        
        # Esperar a que se cargue el botón del acordeón
        try:
            page.wait_for_selector('button.accordion-button', timeout=10000)
            print("Botón de acordeón encontrado")
            
            # Buscar el botón específico con el texto "TASAS APLICABLES"
            buttons = page.query_selector_all('button.accordion-button')
            print(f"Encontrados {len(buttons)} botones de acordeón")
            
            for idx, button in enumerate(buttons):
                text = button.inner_text()
                print(f"  Botón {idx}: {text[:50]}...")
                if 'TASAS APLICABLES' in text.upper():
                    print(f"Haciendo click en botón: {text.strip()}")
                    button.click()
                    # Esperar a que se expanda el contenido
                    page.wait_for_timeout(2000)
                    break
            
            # Esperar a que aparezca la tabla
            page.wait_for_selector('table', timeout=10000)
            print("Tabla encontrada después de expandir acordeón")
            
        except Exception as e:
            print(f"Error al expandir acordeón: {e}")
        
        html_content = page.content()
        browser.close()
        print(f"Página descargada con Playwright: {len(html_content)} caracteres")
        return html_content

def parse_rates(html_content):
    """Parsea las tasas de plazo fijo del HTML"""
    soup = BeautifulSoup(html_content, 'html.parser')
    rates = []
    vigencia = None
    
    print("\nBuscando tablas en la página...")
    
    # Buscar todas las tablas
    tables = soup.find_all('table')
    print(f"Encontradas {len(tables)} tablas")
    
    for idx, table in enumerate(tables):
        print(f"\nAnalizando tabla {idx}...")
        
        # Buscar headers
        headers = table.find_all('th')
        if headers:
            header_texts = [h.get_text(strip=True) for h in headers]
            print(f"  Headers: {header_texts}")
        
        # Buscar filas de datos
        rows = table.find_all('tr')
        print(f"  Filas encontradas: {len(rows)}")
        
        found_rates = {}
        
        for row in rows:
            cells = row.find_all(['td', 'th'])
            if len(cells) >= 4:  # ID, Descripción, TNA, TEA, ...
                # La estructura es: ID, Descripción, TNA, TEA, TEM, + info
                id_text = cells[0].get_text(strip=True) if len(cells) > 0 else ""
                desc_text = cells[1].get_text(strip=True) if len(cells) > 1 else ""
                tna_text = cells[2].get_text(strip=True) if len(cells) > 2 else ""
                tea_text = cells[3].get_text(strip=True) if len(cells) > 3 else ""
                
                # Solo procesar si es plazo fijo en pesos
                if 'pesos' not in desc_text.lower():
                    continue
                
                print(f"    Fila: {desc_text[:70]}...")
                
                # Buscar patrón de días en la descripción
                # Ejemplo: "de 30 a 59 días", "30 a 59 desde", "de 30-59 días"
                # Puede haber texto adicional después como "desde $ 1000"
                plazo_match = re.search(r'(?:de\s+)?(\d+)\s*(?:a|-)\s*(\d+)', desc_text, re.IGNORECASE)
                
                if plazo_match:
                    plazo_min = int(plazo_match.group(1))
                    plazo_max = int(plazo_match.group(2))
                    
                    # Extraer porcentajes (quitar el símbolo %)
                    tna_match = re.search(r'([0-9,\.]+)\s*%?', tna_text)
                    tea_match = re.search(r'([0-9,\.]+)\s*%?', tea_text)
                    
                    if tna_match and tea_match:
                        try:
                            tna = float(tna_match.group(1).replace(',', '.'))
                            tea = float(tea_match.group(1).replace(',', '.'))
                            
                            # Validar rangos razonables (para pesos debería ser >10%)
                            if 10 <= tna <= 99 and 10 <= tea <= 99:
                                rate_key = (plazo_min, plazo_max, tna, tea)
                                
                                if rate_key not in found_rates:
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
                                    print(f"      ✓ {plazo_min}-{plazo_max} días: TNA={tna}% TEA={tea}%")
                        except ValueError as e:
                            print(f"      ✗ Error parseando: {e}")
                            continue
        
        if found_rates:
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
        'banco': 'BANCOCHUBUT',
        'source_url': BANCOCHUBUT_URL,
        'rates': rates
    }
    
    basic_file = output_dir / 'bancochubut_rates.json'
    with open(basic_file, 'w', encoding='utf-8') as f:
        json.dump(basic_output, f, indent=2, ensure_ascii=False)
    print(f"\nGuardado formato básico: {basic_file}")
    
    # Formato normalizado (compatible con otros scrapers)
    json_dir = output_dir / 'json'
    json_dir.mkdir(exist_ok=True)
    
    normalized_output = {
        'timestamp': datetime.now().isoformat(),
        'url': BANCOCHUBUT_URL,
        'banco': 'BANCOCHUBUT',
        'source_type': 'html_accordion',
        'source_url': BANCOCHUBUT_URL,
        'currencies': {
            'PESOS': rates
        }
    }
    
    normalized_file = json_dir / 'bancochubut_rates_normalized.json'
    with open(normalized_file, 'w', encoding='utf-8') as f:
        json.dump(normalized_output, f, indent=2, ensure_ascii=False)
    print(f"Guardado formato normalizado: {normalized_file}")
    
    return basic_file, normalized_file

def save_to_csv(rates, output_dir='data'):
    """Guarda las tasas en formato CSV"""
    csv_dir = Path(output_dir) / 'csv'
    csv_dir.mkdir(parents=True, exist_ok=True)
    
    csv_file = csv_dir / 'bancochubut_rates.csv'
    
    if rates:
        fieldnames = ['plazo', 'plazo_min', 'plazo_max', 'plazo_promedio', 'tna', 'tea', 'moneda', 'tipo', 'vigencia']
        
        with open(csv_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rates)
    
    print(f"Guardado CSV: {csv_file}")
    return csv_file

def main():
    parser = argparse.ArgumentParser(description='Scraper de tasas de plazo fijo de Banco Chubut')
    parser.add_argument('--output-dir', default='data', help='Directorio de salida (default: data)')
    parser.add_argument('--to-json-dir', action='store_true', help='Guardar en data/json/ y data/csv/')
    args = parser.parse_args()
    
    try:
        if not HAS_PLAYWRIGHT:
            print("Error: Playwright no está instalado. Instalar con: pip install playwright")
            print("Luego ejecutar: playwright install chromium")
            return 1
        
        # Descargar página con Playwright
        html_content = fetch_page_with_playwright(BANCOCHUBUT_URL)
        
        # Parsear tasas
        rates = parse_rates(html_content)
        
        if not rates:
            print("\n⚠️ No se encontraron tasas")
            # Guardar HTML para debugging
            debug_file = Path('data') / 'bancochubut_debug.html'
            debug_file.parent.mkdir(exist_ok=True)
            debug_file.write_text(html_content, encoding='utf-8')
            print(f"HTML guardado para debugging: {debug_file}")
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
                print(f"  - {rate['plazo']}: TNA={rate['tna']}% TEA={rate['tea']}%")
        
    except Exception as e:
        print(f"Error durante el scraping: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0

if __name__ == '__main__':
    exit(main())
