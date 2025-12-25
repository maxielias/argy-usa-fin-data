"""
Scraper Banco ICBC - Simulador Plazo Fijo Tradicional

Extrae tasas TNA y TEA del simulador de plazo fijo de ICBC usando Playwright.

Uso:
  .venv\Scripts\python.exe scrape_icbc.py --montos 1000000 --plazos 30 --cliente no --to-json-dir

Parámetros:
  --montos           Lista de montos separados por coma
  --plazos           Lista de plazos en días separados por coma  
  --cliente          si/no (default: no)
  --headless         Modo headless (default: True)
  --to-json-dir      Guardar en data/json/ también
"""
import asyncio
import json
import re
import csv
from pathlib import Path
from datetime import datetime

try:
    from playwright.async_api import async_playwright
except Exception:
    async_playwright = None


URL_BASE = "https://www.icbc.com.ar/personas/productos-servicios/inversiones/plazo-fijo"


def normalize_plazo(plazo: int) -> str:
    return f"{plazo} días"


async def run_simulations(montos, plazos, segmentos, cliente_si, headless: bool):
    """Ejecuta simulaciones en el simulador ICBC."""
    results = []
    if async_playwright is None:
        raise RuntimeError('Playwright no está instalado')

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=headless, args=['--no-sandbox', '--disable-setuid-sandbox'])
        page = await browser.new_page()

        # Navegar a página base
        await page.goto(URL_BASE, wait_until='domcontentloaded', timeout=60000)
        await page.wait_for_timeout(2000)

        # Cerrar banner cookies
        try:
            btn_cookie = page.locator('button', has_text=re.compile('acept', re.I))
            await btn_cookie.first.click(timeout=2000)
        except:
            pass

        # Scroll y esperar inputs
        await page.evaluate('window.scrollBy(0, 2000)')
        await page.wait_for_timeout(1500)
        
        try:
            await page.wait_for_selector('input[id^="amount-slider-text-"], input[id^="time-slider-text-"]', timeout=10000)
            print('[*] Simulador cargado, inputs detectados')
        except Exception as e:
            print(f'[!] Error cargando simulador: {e}')
            await browser.close()
            return results

        # Detectar frame del simulador
        simulator_frame = None
        for frame in page.frames:
            try:
                if 'insuit.net' in frame.url:
                    simulator_frame = frame
                    print(f"[*] Frame simulador detectado")
                    break
            except:
                pass

        def all_frames():
            """Retorna lista de frames con simulador primero."""
            frames = [page]
            if simulator_frame:
                frames.insert(0, simulator_frame)
            frames.extend([f for f in page.frames if f not in frames])
            return frames

        async def set_value(selectors, value):
            """Setea valor en input usando JavaScript."""
            for frame in all_frames():
                for sel in selectors:
                    el = await frame.query_selector(sel)
                    if el:
                        try:
                            js_code = f"""
                            (() => {{
                                const selectors = {repr(selectors)};
                                let el = null;
                                for (const sel of selectors) {{
                                    el = document.querySelector(sel);
                                    if (el) break;
                                }}
                                if (el) {{
                                    el.value = '{value}';
                                    el.dispatchEvent(new Event('input', {{ bubbles: true }}));
                                    el.dispatchEvent(new Event('change', {{ bubbles: true }}));
                                    return el.value;
                                }}
                                return null;
                            }})()
                            """
                            result = await frame.evaluate(js_code)
                            if result:
                                print(f"[*] Input set: {value}")
                                return True
                        except Exception:
                            pass
            return False

        async def click_simular():
            """Clickea el botón Simular."""
            for frame in all_frames():
                btn = await frame.query_selector('button[id^="simular-"]')
                if btn:
                    try:
                        await frame.evaluate("el => el.click()", btn)
                        await frame.wait_for_timeout(800)
                        print(f"[+] Botón Simular clickeado")
                        return True
                    except Exception:
                        pass
            print('[!] No se pudo clickear Simular')
            return False

        async def extract_rates():
            """Extrae TNA y TEA del HTML usando regex."""
            tna, tea = None, None
            for frame in all_frames():
                try:
                    html = await frame.content()
                    # Buscar patrón: números con % (ej: 23.30%)
                    percentages = re.findall(r'(\d{1,2}[.,]\d{2})\s*%', html)
                    if len(percentages) >= 2:
                        tna = float(percentages[0].replace(',', '.'))
                        tea = float(percentages[1].replace(',', '.'))
                        print(f"[+] Extraído: TNA={tna}, TEA={tea}")
                        return tna, tea
                except Exception:
                    pass
            return None, None

        # Iterar montos y plazos
        for monto in montos:
            for plazo in plazos:
                print(f"\n[*] Simulando: monto={monto}, plazo={plazo}")
                
                # Setear valores
                await set_value(['input[id^="amount-slider-text-"]'], monto)
                await set_value(['input[id^="time-slider-text-"]'], plazo)
                
                # Clickear Simular
                if not await click_simular():
                    results.append({
                        'plazo': normalize_plazo(plazo),
                        'tna': None,
                        'tea': None,
                        'moneda': 'PESOS',
                        'monto': monto,
                        'cliente': 'SI' if cliente_si else 'NO',
                        'importe': None,
                        'intereses': None,
                        'source_snippet': None
                    })
                    continue
                
                # Esperar resultado
                print("[*] Esperando resultado...")
                try:
                    await page.wait_for_function(
                        "document.querySelector('[id*=\"table-result\"]')?.innerHTML?.length > 100",
                        timeout=90000
                    )
                    print("[+] Resultado detectado")
                except Exception:
                    print("[!] Timeout esperando resultado")
                    results.append({
                        'plazo': normalize_plazo(plazo),
                        'tna': None,
                        'tea': None,
                        'moneda': 'PESOS',
                        'monto': monto,
                        'cliente': 'SI' if cliente_si else 'NO',
                        'importe': None,
                        'intereses': None,
                        'source_snippet': None
                    })
                    continue
                
                # Extraer datos
                await page.wait_for_timeout(2000)
                tna, tea = await extract_rates()
                
                results.append({
                    'plazo': normalize_plazo(plazo),
                    'tna': tna,
                    'tea': tea,
                    'moneda': 'PESOS',
                    'monto': monto,
                    'cliente': 'SI' if cliente_si else 'NO',
                    'importe': None,
                    'intereses': None,
                    'source_snippet': None
                })

        await browser.close()
    
    return results


def save_outputs(results, out_json=None, out_csv=None, to_json_dir=False):
    """Guarda resultados en JSON y CSV."""
    p = Path('data')
    p.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().isoformat()
    norm = {
        'timestamp': timestamp,
        'url': URL_BASE,
        'banco': 'ICBC',
        'source_url': URL_BASE,
        'currencies': {
            'PESOS': results
        }
    }

    if out_json:
        Path(out_json).parent.mkdir(parents=True, exist_ok=True)
        with open(out_json, 'w') as f:
            json.dump(results, f, indent=2)
        print(f"[+] Guardado JSON en {out_json}")

    if to_json_dir:
        json_dir = Path('data/json')
        json_dir.mkdir(parents=True, exist_ok=True)
        json_file = json_dir / 'icbc_rates_normalized.json'
        with open(json_file, 'w') as f:
            json.dump(norm, f, indent=2)
        print(f"[+] Guardado JSON canónico en {json_file}")

    if out_csv:
        Path(out_csv).parent.mkdir(parents=True, exist_ok=True)
        with open(out_csv, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=results[0].keys() if results else [])
            writer.writeheader()
            writer.writerows(results)
        print(f"[+] Guardado CSV en {out_csv}")


async def main_async(args):
    """Función principal asíncrona."""
    montos = [int(x) for x in args.montos.split(',')] if args.montos else [100000]
    plazos = [int(x) for x in args.plazos.split(',')] if args.plazos else [30, 60, 90, 180, 365]
    segmentos = [int(x) for x in args.segmentos.split(',')] if hasattr(args, 'segmentos') and args.segmentos else [1]

    results = await run_simulations(
        montos=montos,
        plazos=plazos,
        segmentos=segmentos,
        cliente_si=args.cliente.lower() == 'si' if hasattr(args, 'cliente') else False,
        headless=not args.no_headless if hasattr(args, 'no_headless') else True
    )

    out_json = args.out_json if hasattr(args, 'out_json') and args.out_json else 'data/icbc_rates.json'
    out_csv = args.out_csv if hasattr(args, 'out_csv') and args.out_csv else 'data/csv/icbc_rates.csv'
    to_json_dir = args.to_json_dir if hasattr(args, 'to_json_dir') else False

    save_outputs(results, out_json=out_json, out_csv=out_csv, to_json_dir=to_json_dir)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Scraper ICBC Plazo Fijo')
    parser.add_argument('--montos', default='1000000', help='Montos separados por coma')
    parser.add_argument('--plazos', default='30', help='Plazos en días separados por coma')
    parser.add_argument('--segmentos', default='1', help='Segmentos separados por coma')
    parser.add_argument('--cliente', default='no', help='si o no')
    parser.add_argument('--no-headless', action='store_true', help='Mostrar navegador')
    parser.add_argument('--out-json', default=None, help='Archivo JSON de salida')
    parser.add_argument('--out-csv', default=None, help='Archivo CSV de salida')
    parser.add_argument('--to-json-dir', action='store_true', help='Guardar también JSON normalizado')
    
    args = parser.parse_args()
    asyncio.run(main_async(args))
