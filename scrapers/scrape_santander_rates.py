"""
Scraper Santander: descarga PDF con tasas y extrae valores.

Flujo:
- Recupera la página `https://www.santander.com.ar/personas/inversiones/super-plazo-fijo`
- Busca el elemento `<a id="btnEdit" href="/api/files/...pdf">` y construye la URL completa
- Descarga el PDF, extrae texto con PyPDF2 y busca líneas con porcentajes
- Guarda `data/santander_rates.json` y `data/csv/santander_rates.csv`

"""
import re
import requests
from pathlib import Path
import json
import csv
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from datetime import datetime
try:
    from PyPDF2 import PdfReader
except Exception:
    try:
        from pypdf import PdfReader
    except Exception:
        PdfReader = None

BASE = "https://www.santander.com.ar"
PAGE_URL = "https://www.santander.com.ar/personas/inversiones/super-plazo-fijo"


def fetch_pdf_url() -> str:
    # Usar cabeceras tipo navegador para evitar bloqueos 403
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "es-AR,es;q=0.9,en;q=0.8",
    }
    resp = requests.get(PAGE_URL, headers=headers, timeout=20)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "lxml")
    a = soup.find("a", id="btnEdit")
    if not a:
        # fallback: buscar enlace que apunte a /api/files/Grilla_tasas_
        a = soup.find("a", href=re.compile(r"/api/files/Grilla_tasas_"))
    if not a:
        raise RuntimeError("No se encontró el enlace al PDF en la página de Santander")
    href = a.get("href")
    pdf_url = urljoin(BASE, href)
    return pdf_url


def download_pdf(url: str, dest: Path) -> None:
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "application/pdf,application/octet-stream;q=0.9,*/*;q=0.8",
        "Referer": PAGE_URL,
    }
    resp = requests.get(url, stream=True, headers=headers, timeout=30)
    resp.raise_for_status()
    with dest.open("wb") as f:
        for chunk in resp.iter_content(1024 * 32):
            if chunk:
                f.write(chunk)


def extract_text_from_pdf(path: Path) -> str:
    reader = PdfReader(str(path))
    texts = []
    for page in reader.pages:
        try:
            t = page.extract_text() or ""
        except Exception:
            t = ""
        texts.append(t)
    return "\n".join(texts)


def parse_rates_from_text(text: str):
    # Mejor extracción: buscar triples/plazo-TNA-TEA distribuídos en el texto
    results = []
    text_clean = text.replace('\r', '\n')

    # Patrón típico: <plazo> <TNA>% <TEA>% (puede repetirse en línea)
    triple_re = re.compile(r"\b(\d{1,3})\s+(\d{1,2}[\.,]\d{1,2})%\s+(\d{1,2}[\.,]\d{1,2})%")
    pair_re = re.compile(r"\b(\d{1,3})\s+(\d{1,2}[\.,]\d{1,2})%")

    seen_plazos = set()

    for m in triple_re.finditer(text_clean):
        plazo = int(m.group(1))
        tna = float(m.group(2).replace(',', '.'))
        tea = float(m.group(3).replace(',', '.'))
        snippet_start = max(0, m.start() - 40)
        snippet_end = min(len(text_clean), m.end() + 40)
        snippet = text_clean[snippet_start:snippet_end].strip().replace('\n', ' ')
        results.append({
            'plazo': plazo,
            'tna': tna,
            'tea': tea,
            'moneda': 'ARS',
            'source_snippet': snippet
        })
        seen_plazos.add(plazo)

    # Buscar pares (plazo + TNA) si no tenemos TEA
    for m in pair_re.finditer(text_clean):
        plazo = int(m.group(1))
        if plazo in seen_plazos:
            continue
        tna = float(m.group(2).replace(',', '.'))
        snippet_start = max(0, m.start() - 40)
        snippet_end = min(len(text_clean), m.end() + 40)
        snippet = text_clean[snippet_start:snippet_end].strip().replace('\n', ' ')
        results.append({
            'plazo': plazo,
            'tna': tna,
            'tea': None,
            'moneda': 'ARS',
            'source_snippet': snippet
        })
        seen_plazos.add(plazo)

    # Seleccionar la mejor entrada por plazo (preferir TNA > 1 y TEA presente)
    best = {}
    for r in results:
        p = r.get('plazo')
        if p is None:
            continue
        cur = best.get(p)
        if cur is None:
            best[p] = r
            continue
        # Preferir entradas con TEA no nulo
        cur_has_tea = cur.get('tea') is not None
        r_has_tea = r.get('tea') is not None
        if r_has_tea and not cur_has_tea:
            best[p] = r
            continue
        # Si ambos tienen TEA o ninguno, preferir mayor TNA
        if (r.get('tna') or 0) > (cur.get('tna') or 0):
            best[p] = r

    results_final = sorted(best.values(), key=lambda r: r.get('plazo'))
    return results_final


def save_outputs(results, raw_text, pdf_path: Path):
    p = Path("data")
    p.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().isoformat()
    # Estructura final: incluir lista 'rates' con objetos {plazo,tna,tea,moneda,source_snippet}
    out = {
        "timestamp": timestamp,
        "source_pdf": str(pdf_path),
        "url": PAGE_URL,
        "rates": results,
        "raw_text_excerpt": raw_text[:4000]
    }
    out_path = p / "santander_rates.json"
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")

    # CSV estandarizado
    csv_dir = p / "csv"
    csv_dir.mkdir(parents=True, exist_ok=True)
    csv_path = csv_dir / "santander_rates.csv"
    with csv_path.open("w", newline='', encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["banco", "timestamp", "plazo", "tna", "tea", "moneda", "source_snippet"])
        for r in results:
            writer.writerow([
                "Santander",
                timestamp,
                r.get("plazo", ""),
                r.get("tna", ""),
                r.get("tea", ""),
                r.get("moneda", ""),
                r.get("source_snippet", "")
            ])

    print(f"[+] Guardado JSON en {out_path}")
    print(f"[+] Guardado CSV en {csv_path}")
    # Además escribir JSON normalizado para consistencia con otros scrapers
    pesos = []
    for r in results:
        plazo = r.get('plazo')
        if plazo is None:
            continue
        pesos.append({
            'monto': None,
            'plazo': f"{plazo} días" if isinstance(plazo, int) else str(plazo),
            'tna': r.get('tna'),
            'tea': r.get('tea'),
            'moneda': r.get('moneda', 'ARS'),
            'source_snippet': r.get('source_snippet')
        })

    norm = {
        'timestamp': timestamp,
        'url': PAGE_URL,
        'banco': 'SANTANDER',
        'source_url': str(pdf_path),
        'currencies': {'PESOS': pesos}
    }
    norm_path = p / 'santander_rates_normalized.json'
    norm_path.write_text(json.dumps(norm, indent=2, ensure_ascii=False), encoding='utf-8')
    # CSV normalizado (coincide con exporter expectations)
    csv_norm_path = p / 'csv' / 'santander_rates_normalized.csv'
    with csv_norm_path.open('w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(["banco", "timestamp", "monto", "plazo", "tna", "tea", "moneda", "source_snippet", "source_url"])
        for row in norm['currencies']['PESOS']:
            writer.writerow([
                'SANTANDER',
                timestamp,
                row.get('monto', ''),
                row.get('plazo', ''),
                row.get('tna', ''),
                row.get('tea', ''),
                row.get('moneda', ''),
                row.get('source_snippet', ''),
                norm.get('source_url', '')
            ])
    print(f"[+] Guardado JSON normalizado en {norm_path}")
    print(f"[+] Guardado CSV normalizado en {csv_norm_path}")


def main():
    try:
        print("[*] Buscando URL del PDF en la página de Santander...")
        pdf_url = fetch_pdf_url()
        print(f"[*] PDF encontrado: {pdf_url}")
    except Exception as e:
        print(f"[!] No se pudo obtener la página principal ({e}), intentando URL conocida de fallback...")
        # Fallback a una ruta conocida observada en DevTools
        pdf_url = urljoin(BASE, "/api/files/Grilla_tasas_7334ead51c.pdf")
        print(f"[*] Intentando fallback PDF: {pdf_url}")

    try:
        p = Path("data")
        p.mkdir(parents=True, exist_ok=True)
        pdf_path = p / Path(pdf_url).name
        print(f"[*] Descargando PDF a {pdf_path}...")
        download_pdf(pdf_url, pdf_path)
        print("[*] Extrayendo texto del PDF...")
        text = extract_text_from_pdf(pdf_path)
        print("[*] Parseando tasas desde el texto...")
        results = parse_rates_from_text(text)
        save_outputs(results, text, pdf_path)
    except Exception as e:
        print(f"[-] Error durante descarga/parseo: {e}")


if __name__ == '__main__':
    main()
