# Stock Analysis Pipeline

Este repositorio contiene un pipeline para descargar información financiera por ticker usando `mstarpy`, normalizarla y persistirla en disco para su uso en una webapp.

Archivos principales
- `stock_pipeline.py`: pipeline principal — descarga (paralela por tickers), caching, retries/backoff, persistencia (JSON + Parquet) y función `load_table`.
- `tickers.txt`: lista prearmada de tickers usada como entrada automática.
- `data_server.py`: API minimal en FastAPI que expone endpoints para listar tickers, métodos y servir datos.

Cómo ejecutar el pipeline (PowerShell)

Activa el entorno virtual (opcional):
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass; .\.venv\Scripts\Activate.ps1
```

Ejecutar pipeline con la lista de `tickers.txt` (usa `mstarpy` instalado):
```powershell
.\.venv\Scripts\python -c "from stock_pipeline import pipeline; ticks = [l.strip() for l in open('tickers.txt') if l.strip()]; pipeline(ticks, ['analysisData','analysisReport','BalanceSheet'], out_dir='data', use_mock=False, workers=6, retries=3, backoff_factor=1.0, force=False)"
```

Iniciar el servidor (FastAPI + Uvicorn):
```powershell
.\.venv\Scripts\python -m uvicorn data_server:app --reload --port 8000
```

Endpoints útiles
- `GET /tickers` — lista tickers en `data/`.
- `GET /tickers/{ticker}/methods` — lista métodos disponibles.
- `GET /data/{ticker}/{method}` — devuelve hasta `limit` filas como JSON.
- `GET /raw/{ticker}/{method}` — devuelve el JSON crudo guardado.

Ejemplo rápido (fetch desde browser/JS):
```js
async function fetchTable(ticker, method){
  const res = await fetch(`/data/${ticker}/${method}?limit=50`);
  if(!res.ok) throw new Error(await res.text());
  return res.json();
}

// uso
fetchTable('AAPL','analysisData').then(console.log).catch(console.error);
```

Notas
- El pipeline usa caching: si el archivo `data/{TICKER}/{method}.json` ya existe, lo deja como está a menos que pases `force=True`.
- Las llamadas a `mstarpy` se reintentan `retries` veces con backoff exponencial.

Sección: Scrapers de Plazo Fijo
--------------------------------

Este repositorio contiene además scrapers simples para consultar tasas de plazo fijo de bancos:

- `scrape_bbva_rates.py`: consulta el endpoint público de BBVA y genera JSON/CSV.
- `scrape_galicia_rates.py`: consulta el endpoint público de Banco Galicia y genera JSON/CSV.

Ambos scripts aceptan opcionalmente:

- `--save-csv`: guarda además un CSV en `data/csv/`.
- `--montos`: lista de montos a simular (ej. `--montos 1000000 2000000`).

También hay una utilidad:

- `tools/export_json_to_csv.py`: convierte `data/*.json` (BBVA/Galicia) a CSV en `data/csv/` y mueve JSON originales a `data/json/`.
 - `tools/export_json_to_csv.py`: convierte `data/*.json` (BBVA/Galicia) a CSV en `data/csv/` y mueve JSON originales a `data/json/`.

Santander (PDF) Playwright scraper
----------------------------------

El PDF de tasas de Banco Santander a veces bloquea `requests`. Se incluyó un scraper que usa Playwright para descargar el PDF como un navegador real:

- `scrape_santander_playwright.py`: abre la página con Chromium, extrae la URL del PDF y lo descarga usando la sesión del navegador. Luego extrae texto y genera `data/santander_rates.json` en formato estructurado y `data/csv/santander_rates.csv`.

Formato de salida (Santander):

- JSON: `data/santander_rates.json` contiene `rates` — lista de objetos `{plazo:int, tna:float, tea:float|null, moneda:str, source_snippet:str}`.
- CSV: `data/csv/santander_rates.csv` con cabeceras: `banco,timestamp,plazo,tna,tea,moneda,source_snippet`.

Requisitos para Playwright (instalación en el venv):

```powershell
.\.venv\Scripts\python -m pip install playwright
.\.venv\Scripts\python -m playwright install chromium
```

Luego ejecutar:

```powershell
.\.venv\Scripts\python scrape_santander_playwright.py
```

Ver la sección superior para ejemplos de ejecución en PowerShell.
