"""Debug script para inspeccionar la estructura de BBVA simulador"""

import asyncio
from pathlib import Path

async def debug_bbva():
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        print("ERROR: Playwright no está instalado.")
        return

    url = "https://www.bbva.com.ar/simulador-plazo-fijo/#/"

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        page.set_default_timeout(30000)

        try:
            print("[*] Navegando...")
            await page.goto(url, wait_until="domcontentloaded", timeout=60000)
            await page.wait_for_timeout(4000)
            
            # Llenar monto
            print("[*] Llenando monto...")
            await page.fill('input#text-24', '1000000')
            await page.wait_for_timeout(500)
            
            # Seleccionar 30 días
            print("[*] Seleccionando 30 días...")
            botones = page.locator('text="30 días"')
            print(f"   - Botones encontrados: {await botones.count()}")
            if await botones.count() > 0:
                await botones.first.click(force=True)
                await page.wait_for_timeout(1000)
            
            # Buscar botón Continuar
            print("[*] Buscando botón Continuar...")
            continuars = page.locator('button:has-text("Continuar")')
            print(f"   - Botones Continuar encontrados: {await continuars.count()}")
            if await continuars.count() > 0:
                print("   - Haciendo click en Continuar...")
                await continuars.first.click(force=True)
                await page.wait_for_timeout(3000)
            
            # Ahora buscar los selectores de TNA
            print("[*] Buscando TNA...")
            tnas = page.locator("span.tna__percentage")
            print(f"   - TNA elements found: {await tnas.count()}")
            if await tnas.count() > 0:
                tna_text = await tnas.first.inner_text()
                print(f"   - TNA value: '{tna_text}'")
            
            # Buscar intereses
            print("[*] Buscando intereses...")
            intereses = page.locator("div.tna__value span.span-importe")
            print(f"   - Intereses elements found: {await intereses.count()}")
            if await intereses.count() > 0:
                int_text = await intereses.first.inner_text()
                print(f"   - Intereses value: '{int_text}'")
            
            # Buscar vencimiento
            print("[*] Buscando vencimiento...")
            vencimientos = page.locator("p.plazo")
            print(f"   - Vencimiento elements found: {await vencimientos.count()}")
            if await vencimientos.count() > 0:
                venc_text = await vencimientos.first.inner_text()
                print(f"   - Vencimiento value: '{venc_text}'")
            
            # Guardar HTML para inspección
            html = await page.content()
            Path("debug_bbva.html").write_text(html, encoding="utf-8")
            print("[+] HTML guardado en debug_bbva.html")
            
            # Tomar screenshot
            await page.screenshot(path="debug_bbva.png")
            print("[+] Screenshot guardado en debug_bbva.png")
            
        except Exception as e:
            print(f"[-] Error: {e}")
            import traceback
            traceback.print_exc()
        finally:
            await browser.close()


if __name__ == "__main__":
    asyncio.run(debug_bbva())
