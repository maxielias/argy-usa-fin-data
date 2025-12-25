"""
Scraper Ualá (Playwright)

Aborda la página dinámica en:
  https://www.uala.com.ar/inversiones/plazo-fijo

Flujo:
 - Abrir la página con Playwright
 - Para cada `plazo` (30,60,90,180) y `monto` suministrados:
     - llenar el input `name=amount`
     - hacer click en el botón del plazo
     - esperar que `#final-amount` se actualice
     - leer el porcentaje visible más prominente y el monto final
 - Guardar `data/uala_rates_normalized.json` y opcional CSV

Requiere: Playwright instalado y navegadores (.
  .\.venv\Scripts\python -m playwright install chromium)
"""
from pathlib import Path
import json
import csv
import re
from datetime import datetime
from typing import List, Optional

from playwright.sync_api import sync_playwright

PAGE_URL = "https://www.uala.com.ar/inversiones/plazo-fijo"


def fmt_amount_for_input(amount: int) -> str:
    # Formatear como la UI espera: 1.000.000,00
    s = f"{amount:,}"
    # Python usa comas como separador de miles en el locale por defecto del formato anterior
    s = s.replace(',', '.')
    return s + ",00"


def extract_number_from_currency(s: str) -> Optional[float]:
    if not s:
        return None
    t = re.sub(r"[^0-9,.-]", "", s)
    if not t:
        return None
    # manejar miles '.' y decimales ',' -> convertir a float
    if t.count(',') == 1 and t.count('.') >= 1:
        t = t.replace('.', '')
    t = t.replace('.', '').replace(',', '.')
    try:
        return float(t)
    except Exception:
        return None


def extract_percent(s: str) -> Optional[float]:
    if not s:
        return None
    m = re.search(r"([0-9]{1,2}(?:[\.,][0-9]{1,2})?)%", s)
    if not m:
        return None
    return float(m.group(1).replace(',', '.'))


def run(montos: Optional[List[int]] = None, plazos: Optional[List[int]] = None, save_csv: bool = False):
    if montos is None:
        montos = [1_000_000]
    if plazos is None:
        plazos = [30, 60, 90, 180]

    results = []
    timestamp = datetime.now().isoformat()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(user_agent=("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                                             "AppleWebKit/537.36 (KHTML, like Gecko) "
                                             "Chrome/120.0.0.0 Safari/537.36"))
        page = ctx.new_page()
        page.goto(PAGE_URL, timeout=60000)
        page.wait_for_timeout(2200)

        # Capturar respuestas XHR/json durante las interacciones
        captured_json = []
        def _on_response(resp):
            try:
                url = resp.url.lower()
                interesting = any(k in url for k in ('simul', 'plazo', 'plazofijo', 'simulador', 'tas', 'tna', 'tea', 'inversiones', 'calcular', 'rate'))
                if interesting:
                    # intentar extraer JSON o texto corto
                    entry = {'url': resp.url, 'status': resp.status}
                    try:
                        entry['json'] = resp.json()
                    except Exception:
                        try:
                            txt = resp.text()
                            entry['text'] = txt[:400]
                        except Exception:
                            entry['text'] = None
                    captured_json.append(entry)
            except Exception:
                pass

        page.on('response', _on_response)

        for monto in montos:
            amt_str = fmt_amount_for_input(monto)
            # llenar input
            try:
                inp = page.locator('input[name="amount"]')
                inp.click()
                # escribir valor formateado y disparar eventos input/change
                page.evaluate("(o)=>{const el=document.querySelector(o.sel); if(el){el.value=o.val; el.dispatchEvent(new Event('input',{bubbles:true})); el.dispatchEvent(new Event('change',{bubbles:true})); el.blur();}}", {"sel": 'input[name="amount"]', "val": amt_str})
                page.wait_for_timeout(1200)
                # intentar enviar Enter para forzar calculo (algunas SPAs lo usan)
                try:
                    page.press('input[name="amount"]', 'Enter')
                except Exception:
                    pass
                # intentar click en botón 'Simular' o 'Calcular' si existe
                try:
                    sim = page.locator("text=Simular")
                    if sim.count() > 0:
                        sim.first.click(force=True)
                        page.wait_for_timeout(800)
                except Exception:
                    pass
            except Exception as e:
                print(f"[-] No pude rellenar monto: {e}")

            for plazo in plazos:
                try:
                    # click en botón de plazo (buscar span con texto exacto)
                    btn = page.locator(f"xpath=//span[normalize-space(text())='{plazo}']")
                    if btn.count() == 0:
                        # intentar alternativa: botón dentro de control de plazos
                        btn = page.locator(f"xpath=//button[.//span[text()='{plazo}']]")
                    if btn.count() == 0:
                        print(f"[!] No encontré botón para plazo {plazo}")
                        continue
                    btn.first.click(force=True)
                    page.wait_for_timeout(1200)
                    # revisar respuestas XHR capturadas y buscar datos numéricos
                    if captured_json:
                        for c in captured_json:
                            try:
                                s = str(c.get('json'))[:400]
                            except Exception:
                                s = ''
                            print(f"    [xhr] {c.get('url')} -> {s}")

                    # esperar final amount y leerlo
                    try:
                        page.wait_for_selector('#final-amount', timeout=5000)
                        final_text = page.locator('#final-amount').inner_text()
                    except Exception:
                        final_text = ''
                    # DEBUG: mostrar valor raw del input y final_amount
                    try:
                        cur_val = page.evaluate("() => { const el=document.querySelector('input[name=\"amount\"]'); return el ? el.value : null }")
                    except Exception:
                        cur_val = None
                    print(f"    [debug] input.value={cur_val} final_text='{final_text}'")
                    final_val = extract_number_from_currency(final_text)

                    # Buscar porcentaje visible más cercano: tomamos el primer span con '%' visible
                    perc = None
                    try:
                        pct_loc = page.locator("xpath=//span[contains(text(), '%')]")
                        if pct_loc.count() > 0:
                            # iterar primeros 6 candidatos y elegir el que parezca mayor (tasa)
                            candidates = min(pct_loc.count(), 10)
                            best = None
                            for i in range(candidates):
                                txt = pct_loc.nth(i).inner_text()
                                val = extract_percent(txt)
                                print(f"    [debug] pct_candidate[{i}]='{txt}' -> {val}")
                                if val is not None:
                                    # preferir mayores
                                    if best is None or val > best:
                                        best = val
                            perc = best
                    except Exception:
                        perc = None

                    entry = {
                        'monto': monto,
                        'plazo': f"{plazo} días",
                        'tna': perc,
                        'tea': None,
                        'moneda': 'PESOS',
                        'importe': final_val,
                        'intereses': (final_val - monto) if (final_val is not None) else None,
                        'vencimiento': None,
                        'source_snippet': final_text[:200]
                    }
                    results.append(entry)
                    print(f"[+] {monto} {plazo}d -> tna={perc} final={final_val}")
                except Exception as e:
                    print(f"[-] Error al procesar plazo {plazo} monto {monto}: {e}")

        browser.close()

    # Guardar normalizado
    p = Path('data')
    p.mkdir(parents=True, exist_ok=True)
    norm = {
        'timestamp': timestamp,
        'url': PAGE_URL,
        'banco': 'UALA',
        'source_url': PAGE_URL,
        'currencies': {'PESOS': results}
    }
    out_path = p / 'uala_rates_normalized.json'
    out_path.write_text(json.dumps(norm, indent=2, ensure_ascii=False), encoding='utf-8')
    print(f"[+] Guardado JSON normalizado en {out_path}")

    if save_csv:
        csv_dir = p / 'csv'
        csv_dir.mkdir(parents=True, exist_ok=True)
        csv_path = csv_dir / 'uala_rates_normalized.csv'
        with csv_path.open('w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['banco', 'timestamp', 'monto', 'plazo', 'tna', 'tea', 'moneda', 'importe', 'intereses', 'vencimiento', 'source_url'])
            for r in results:
                writer.writerow([
                    'UALA',
                    timestamp,
                    r.get('monto', ''),
                    r.get('plazo', ''),
                    r.get('tna', ''),
                    r.get('tea', ''),
                    r.get('moneda', ''),
                    r.get('importe', ''),
                    r.get('intereses', ''),
                    r.get('vencimiento', ''),
                    PAGE_URL
                ])
        print(f"[+] Guardado CSV en {csv_path}")


def main():
    import argparse
    parser = argparse.ArgumentParser(description='Scrape Ualá plazo fijo using Playwright and export normalized JSON/CSV')
    parser.add_argument('--save-csv', action='store_true', help='Guardar también CSV en data/csv/')
    parser.add_argument('--montos', nargs='*', type=int, help='Montos a probar, ej: --montos 1000000 2000000')
    parser.add_argument('--plazos', nargs='*', type=int, help='Plazos en días, ej: --plazos 30 60 90')
    args = parser.parse_args()
    montos = args.montos if args.montos else None
    plazos = args.plazos if args.plazos else None
    run(montos=montos, plazos=plazos, save_csv=args.save_csv)


if __name__ == '__main__':
    main()
