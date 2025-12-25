"""
Versión simplificada y debugeada de scrape_icbc.py
Se concentra en capturar el HTML completo de cada frame después de que aparece el resultado.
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
URL_TARGET = "https://www.icbc.com.ar/personas/productos-servicios/inversiones/plazo-fijo/plazo-fijo-tradicional"


async def run_simulations(montos, plazos, cliente_si, headless: bool):
    results = []
    if async_playwright is None:
        raise RuntimeError('Playwright no está instalado en el entorno')

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=headless, args=['--no-sandbox', '--disable-setuid-sandbox'])
        page = await browser.new_page()

        # Navegar a la página base
        await page.goto(URL_BASE, wait_until='domcontentloaded', timeout=60000)
        await page.wait_for_timeout(2000)

        # Cerrar banner de cookies
        try:
            btn_cookie = page.locator('button', has_text=re.compile('acept', re.I))
            await btn_cookie.first.click(timeout=2000)
        except:
            pass

        # Scroll y esperar inputs del simulador
        await page.evaluate('window.scrollBy(0, 2000)')
        await page.wait_for_timeout(1500)
        
        try:
            await page.wait_for_selector('input[id^="amount-slider-text-"], input[id^="time-slider-text-"]', timeout=10000)
            print('[*] Simulador cargado')
        except Exception as e:
            print(f'[!] Error: {e}')
            await browser.close()
            return results

        # Buscar el frame del simulador
        simulator_frame = None
        for frame in page.frames:
            try:
                if 'insuit.net' in frame.url or 'config_iframe' in frame.url:
                    simulator_frame = frame
                    print(f"[*] Frame simulador: {frame.url[:60]}")
                    break
            except:
                pass

        def all_frames():
            frames = [page]
            if simulator_frame:
                frames.insert(0, simulator_frame)
            frames.extend([f for f in page.frames if f not in frames])
            return frames

        async def set_value(selectors, value):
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
                                print(f"[*] Valor seteado: {value}")
                                return True
                        except:
                            pass
            return False

        async def click_simular():
            for frame in all_frames():
                btn = await frame.query_selector('button[id^="simular-"]')
                if btn:
                    try:
                        await frame.evaluate("el => el.click()", btn)
                        await frame.wait_for_timeout(800)
                        print(f"[+] Clickeado Simular")
                        return True
                    except:
                        pass
            print('[!] No se pudo clickear Simular')
            return False

        # Proceso principal: iterar montos/plazos
        for monto in montos:
            for plazo in plazos:
                print(f"\n=== Monto: {monto}, Plazo: {plazo} ===")
                
                # Setear valores
                await set_value(['input[id^="amount-slider-text-"]'], monto)
                await set_value(['input[id^="time-slider-text-"]'], plazo)
                
                # Clickear Simular
                if not await click_simular():
                    results.append({
                        'monto': monto,
                        'plazo': plazo,
                        'tna': None,
                        'tea': None,
                        'error': 'No se pudo clickear Simular'
                    })
                    continue
                
                # Esperar resultado
                print("[*] Esperando resultado (máx 90 segundos)...")
                try:
                    await page.wait_for_function(
                        "document.querySelector('[id*=\"table-result\"]')?.innerHTML?.length > 100",
                        timeout=90000
                    )
                    print("[+] Resultado detectado")
                except:
                    print("[!] Timeout esperando resultado")
                    results.append({
                        'monto': monto,
                        'plazo': plazo,
                        'tna': None,
                        'tea': None,
                        'error': 'Timeout esperando resultado'
                    })
                    continue
                
                # Extraer datos: buscar en todos los frames
                await page.wait_for_timeout(3000)
                tna, tea = None, None
                
                for idx, frame in enumerate(all_frames()):
                    try:
                        html = await frame.content()
                        
                        # Buscar patrón: números con % (como 23.30%)
                        # Esperamos: TNA = ~23.30, TEA = ~25.96
                        percentages = re.findall(r'(\d{1,2}[.,]\d{2})\s*%', html)
                        
                        if len(percentages) >= 2:
                            # Convertir a float
                            vals = [float(p.replace(',', '.')) for p in percentages]
                            # El primero debería ser TNA, el segundo TEA
                            tna = vals[0]
                            tea = vals[1] if len(vals) > 1 else None
                            print(f"[+] Encontrados en frame {idx}: TNA={tna}, TEA={tea}")
                            break
                    except:
                        pass
                
                results.append({
                    'monto': monto,
                    'plazo': plazo,
                    'tna': tna,
                    'tea': tea
                })
                
                print(f"[*] Guardado: TNA={tna}, TEA={tea}")

        await browser.close()
    
    return results


async def main_async(args):
    montos = [int(x) for x in args.montos.split(',')] if args.montos else [100000]
    plazos = [int(x) for x in args.plazos.split(',')] if args.plazos else [30, 60, 90, 180, 365]
    
    results = await run_simulations(
        montos=montos,
        plazos=plazos,
        cliente_si=args.cliente.lower() == 'si' if hasattr(args, 'cliente') else False,
        headless=not args.no_headless if hasattr(args, 'no_headless') else True
    )
    
    # Guardar resultados
    output_file = Path('data/icbc_rates_simple.json')
    output_file.parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\n[+] Guardado en {output_file}")
    print(json.dumps(results, indent=2))


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--montos', default='1000000')
    parser.add_argument('--plazos', default='30')
    parser.add_argument('--cliente', default='no')
    parser.add_argument('--no-headless', action='store_true')
    args = parser.parse_args()
    
    asyncio.run(main_async(args))
