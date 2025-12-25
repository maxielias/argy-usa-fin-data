"""
Script de depuración para entender por qué BBVA no actualiza valores
"""

import asyncio
from pathlib import Path
from datetime import datetime

async def debug_bbva():
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        print("ERROR: Playwright no está instalado")
        return

    url = "https://www.bbva.com.ar/simulador-plazo-fijo/#/"

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        page.set_default_timeout(30000)

        try:
            print(f"[*] Navegando a {url}...")
            await page.goto(url, wait_until="domcontentloaded", timeout=60000)
            await page.wait_for_timeout(4000)
            
            # Marcar "Sos cliente" en Sí
            try:
                await page.click('button:has-text("Sí")', force=True)
                await page.wait_for_timeout(300)
                print("[+] 'Sos cliente' marcado")
            except Exception as e:
                print(f"[-] No se pudo marcar Sos cliente: {e}")

            # Ingresar monto
            monto = 1_000_000
            print(f"\n[*] Ingresando monto: {monto}...")
            await page.fill('input#text-24', str(monto))
            await page.wait_for_timeout(300)

            # Seleccionar 30 días
            print("[*] Haciendo click en '30 días'...")
            try:
                await page.click('text="30 días"', force=True)
                await page.wait_for_timeout(500)
            except Exception as e:
                print(f"[-] Error: {e}")

            # Guardartanto antes como después
            print("\n[DEBUG] Contenido ANTES de simular:")
            tna_before = await page.locator("span.tna__percentage").inner_text()
            print(f"  TNA: {tna_before}")

            # Hacer click en botón de simulación
            print("\n[*] Buscando botón de simulación...")
            for selector in ['input#simular', 'button:has-text("Continuar")', 'button:has-text("Simular")']:
                btn = page.locator(selector)
                count = await btn.count()
                print(f"  Selector '{selector}': {count} elementos encontrados")
                if count > 0:
                    print(f"    -> Haciendo click...")
                    try:
                        await btn.first.click(force=True)
                        print(f"    -> Click exitoso")
                    except Exception as e:
                        print(f"    -> Error al hacer click: {e}")
                    break

            # Esperar a que se actualice
            print("\n[*] Esperando actualización (5 segundos)...")
            await page.wait_for_timeout(5000)

            # Revisar después
            print("\n[DEBUG] Contenido DESPUÉS de simular:")
            tna_after = await page.locator("span.tna__percentage").inner_text()
            print(f"  TNA: {tna_after}")

            # Guardar HTML para inspección
            html = await page.content()
            Path("debug_after_click.html").write_text(html, encoding="utf-8")
            print("\n[*] HTML guardado en debug_after_click.html")

            # Hacer screenshot
            await page.screenshot(path="debug_after_click.png")
            print("[*] Screenshot guardado en debug_after_click.png")

        except Exception as e:
            print(f"[-] Error: {e}")
        finally:
            await browser.close()


if __name__ == "__main__":
    asyncio.run(debug_bbva())
