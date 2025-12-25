"""
Scraper para tasas de plazo fijo del BCRA (Banco Central de la República Argentina)
Extrae tasas a 30 días para usar como backup cuando no estén disponibles en bancos individuales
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

# URL de la página de tasas del BCRA
BCRA_URL = "https://www.bcra.gob.ar/BCRAyVos/Plazos_fijos_online.asp"

def fetch_bcra_page(url):
    """Descarga la página HTML del BCRA"""
    print(f"Descargando página del BCRA: {url}")
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }
    # Desactivar verificación SSL para el sitio del BCRA (problema de certificados)
    response = requests.get(url, headers=headers, timeout=30, verify=False)
    response.raise_for_status()
    response.encoding = 'utf-8'
    print(f"Página descargada: {len(response.text)} caracteres")
    return response.text

def clean_bank_name(name):
    """Limpia y normaliza el nombre del banco"""
    if not name:
        return ""
    # Eliminar espacios múltiples
    name = re.sub(r'\s+', ' ', name.strip())
    # Capitalizar correctamente
    return name.title() if name.isupper() else name

def parse_rate(rate_text):
    """Extrae el valor numérico de una tasa (formato: '22,5 %' o '-')"""
    if not rate_text or rate_text.strip() == '-':
        return None
    # Extraer número con posible decimal
    match = re.search(r'(\d+(?:[.,]\d+)?)', rate_text)
    if match:
        # Convertir coma decimal a punto
        return float(match.group(1).replace(',', '.'))
    return None

def parse_bcra_table(html_content):
    """Parsea la tabla HTML del BCRA y extrae las tasas"""
    soup = BeautifulSoup(html_content, 'html.parser')
    
    # Encontrar la tabla con clase específica
    table = soup.find('table', class_='table-BCRA')
    if not table:
        raise ValueError("No se encontró la tabla de tasas del BCRA")
    
    rates = []
    current_category = None
    
    # Iterar por todas las filas del tbody
    for row in table.find_all('tr'):
        # Verificar si es una fila de categoría
        th = row.find('th', attrs={'colspan': '5'})
        if th:
            current_category = th.get_text(strip=True)
            print(f"Categoría encontrada: {current_category}")
            continue
        
        # Verificar si es una fila de datos (tiene td)
        cells = row.find_all('td')
        if len(cells) >= 4:
            # Extraer nombre del banco (primera celda)
            bank_name = clean_bank_name(cells[0].get_text(strip=True))
            
            # Extraer tasas (tercera y cuarta celda, saltando la imagen)
            tna_clientes = parse_rate(cells[2].get_text(strip=True))
            tna_no_clientes = parse_rate(cells[3].get_text(strip=True))
            
            # Extraer enlace si existe (quinta celda)
            enlace = None
            if len(cells) >= 5:
                link = cells[4].find('a')
                if link and link.get('href'):
                    enlace = link.get('href')
            
            # Solo agregar si tiene al menos una tasa válida
            if tna_clientes or tna_no_clientes:
                rate_entry = {
                    'banco': bank_name,
                    'categoria': current_category or 'Sin categoría',
                    'tna_clientes': tna_clientes,
                    'tna_no_clientes': tna_no_clientes,
                    'plazo_dias': 30,
                    'enlace': enlace
                }
                rates.append(rate_entry)
                print(f"  - {bank_name}: Clientes={tna_clientes}% | No clientes={tna_no_clientes}%")
    
    print(f"\nTotal de tasas extraídas: {len(rates)}")
    return rates

def save_to_json(rates, output_dir='data'):
    """Guarda las tasas en formato JSON"""
    output_dir = Path(output_dir)
    output_dir.mkdir(exist_ok=True)
    
    # Formato básico
    basic_output = {
        'timestamp': datetime.now().isoformat(),
        'source': 'BCRA',
        'source_url': BCRA_URL,
        'rates': rates
    }
    
    basic_file = output_dir / 'bcra_rates.json'
    with open(basic_file, 'w', encoding='utf-8') as f:
        json.dump(basic_output, f, indent=2, ensure_ascii=False)
    print(f"Guardado formato básico: {basic_file}")
    
    # Formato normalizado (compatible con otros scrapers)
    json_dir = output_dir / 'json'
    json_dir.mkdir(exist_ok=True)
    
    normalized_output = {
        'timestamp': datetime.now().isoformat(),
        'url': BCRA_URL,
        'banco': 'BCRA',
        'source_type': 'html_table',
        'source_url': BCRA_URL,
        'currencies': {
            'PESOS': []
        }
    }
    
    # Convertir al formato normalizado
    for rate in rates:
        # Crear entrada para clientes si existe
        if rate['tna_clientes']:
            normalized_output['currencies']['PESOS'].append({
                'plazo': '30 días',
                'plazo_min': 30,
                'plazo_max': 30,
                'plazo_promedio': 30,
                'tna': rate['tna_clientes'],
                'tea': None,  # BCRA solo publica TNA
                'moneda': 'PESOS',
                'tipo': 'Clientes',
                'banco': rate['banco'],
                'categoria': rate['categoria'],
                'enlace': rate['enlace'],
                'source_snippet': f"{rate['banco']} - Clientes - TNA: {rate['tna_clientes']}%"
            })
        
        # Crear entrada para no clientes si existe
        if rate['tna_no_clientes']:
            normalized_output['currencies']['PESOS'].append({
                'plazo': '30 días',
                'plazo_min': 30,
                'plazo_max': 30,
                'plazo_promedio': 30,
                'tna': rate['tna_no_clientes'],
                'tea': None,
                'moneda': 'PESOS',
                'tipo': 'No clientes',
                'banco': rate['banco'],
                'categoria': rate['categoria'],
                'enlace': rate['enlace'],
                'source_snippet': f"{rate['banco']} - No clientes - TNA: {rate['tna_no_clientes']}%"
            })
    
    normalized_file = json_dir / 'bcra_rates_normalized.json'
    with open(normalized_file, 'w', encoding='utf-8') as f:
        json.dump(normalized_output, f, indent=2, ensure_ascii=False)
    print(f"Guardado formato normalizado: {normalized_file}")
    
    return basic_file, normalized_file

def save_to_csv(rates, output_dir='data'):
    """Guarda las tasas en formato CSV"""
    csv_dir = Path(output_dir) / 'csv'
    csv_dir.mkdir(parents=True, exist_ok=True)
    
    csv_file = csv_dir / 'bcra_rates.csv'
    
    with open(csv_file, 'w', newline='', encoding='utf-8') as f:
        fieldnames = ['banco', 'categoria', 'tna_clientes', 'tna_no_clientes', 'plazo_dias', 'enlace']
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        
        writer.writeheader()
        writer.writerows(rates)
    
    print(f"Guardado CSV: {csv_file}")
    return csv_file

def main():
    parser = argparse.ArgumentParser(description='Scraper de tasas de plazo fijo del BCRA')
    parser.add_argument('--output-dir', default='data', help='Directorio de salida (default: data)')
    parser.add_argument('--to-json-dir', action='store_true', help='Guardar en data/json/ y data/csv/')
    args = parser.parse_args()
    
    try:
        # Descargar página del BCRA
        html_content = fetch_bcra_page(BCRA_URL)
        
        # Parsear tabla y extraer tasas
        rates = parse_bcra_table(html_content)
        
        if not rates:
            print("⚠️ No se encontraron tasas")
            return
        
        # Guardar resultados
        output_dir = args.output_dir
        save_to_json(rates, output_dir)
        save_to_csv(rates, output_dir)
        
        print(f"\n✅ Scraping completado exitosamente")
        print(f"Total de bancos: {len(set(r['banco'] for r in rates))}")
        print(f"Total de tasas: {len(rates)}")
        
    except Exception as e:
        print(f"❌ Error durante el scraping: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0

if __name__ == '__main__':
    exit(main())
