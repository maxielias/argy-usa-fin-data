# Estructura de Carpetas y Organización del Proyecto

## Jerarquía Final

```
stock-analysis/
├── scrapers/                    # Scripts de extracción de datos
│   ├── scrape_creditoregional.py
│   ├── scrape_sanjuan.py
│   ├── scrape_bancochubut.py
│   ├── scrape_bancosantacruz.py
│   ├── scrape_pampa.py
│   ├── scrape_corrientes.py
│   ├── scrape_bibank.py
│   └── scrape_brubank.py
│
├── scripts/                     # Utilidades y herramientas
│   ├── run_all_scrapes.py       # Ejecuta todos los scrapers
│   ├── aggregate_to_excel.py    # Consolida CSV a Excel/CSV summary
│   └── print_summary.py         # Imprime resumen en consola
│
├── apps/                        # Aplicaciones Flask
│   └── plazos/
│       ├── app.py              # Lista de tasas (índice)
│       ├── app_tasas.py        # Comparador de tasas por plazo
│       └── templates/
│           ├── index.html
│           └── tasas.html
│
├── data/                        # Datos (gitignored)
│   ├── raw/                     # Descargas originales (PDF, PNG, etc.)
│   │   ├── YYYYMMDD_sanjuan.pdf
│   │   ├── brubank_rates.png
│   │   └── ...
│   ├── processed/
│   │   ├── csv/                 # Salidas estructuradas por banco
│   │   │   ├── creditoregional_rates.csv
│   │   │   ├── sanjuan_rates.csv
│   │   │   └── ...
│   │   └── json/                # Salidas normalizadas
│   │       ├── creditoregional_rates_normalized.json
│   │       └── ...
│   └── summary/                 # Agregados consolidados
│       ├── bancos_tasas.csv
│       └── bancos_tasas.xlsx
│
├── notebooks/                   # Jupyter notebooks
│   └── test_api.ipynb
│
├── static/                      # Archivos estáticos (CSS, JS, imágenes)
│   ├── style.css
│   └── debug/
│       └── debug_icbc.png
│
├── templates/                   # (Alterno) Templates compartidas
│
├── tests/                       # (Opcional) Pruebas unitarias
│
├── tools/                       # (Mantener si existe) Herramientas misc
│
├── assets/                      # (Mantener si existe) Insumos
│
├── .gitignore                   # Excluye data/, .venv, etc.
├── .env                         # Variables de entorno (gitignored)
├── requirements.txt             # Dependencias Python
├── README.md                    # Documentación principal
└── ESTRUCTURA.md               # Este archivo
```

## Cambios Principales

### Movimientos de Archivos (Próximas iteraciones)
1. **Scrapers**: Todos los `scrape_*.py` → `/scrapers/`
2. **Scripts**: `run_all_scrapes.py`, `aggregate_to_excel.py`, `print_summary.py` → `/scripts/`
3. **Apps**: `app.py`, `app_tasas.py` → `/apps/plazos/`
4. **Templates**: `index.html`, `tasas.html` → `/apps/plazos/templates/` (o `/templates/` compartido)
5. **Datos descargados**: PDFs, PNGs → `/data/raw/`
6. **Datos procesados**: CSVs → `/data/processed/csv/`, JSONs → `/data/processed/json/`
7. **Agregados**: `bancos_tasas.*` → `/data/summary/`

### Paths Actualizados en Scripts
- `run_all_scrapes.py`: busca en `scrapers/`
- `aggregate_to_excel.py`: lee de `data/processed/csv/`, escribe en `data/summary/`
- `print_summary.py`: lee de `data/processed/csv/`
- `app.py`: templates en `templates/`, datos en `data/processed/`
- `app_tasas.py`: templates en `templates/`, datos en `data/processed/csv/`

### .gitignore Actualizado
- Añadidas: `data/raw/`, `data/processed/`, `data/summary/`, `*.pdf`, `*.png`, `*.xlsx`, `benchmarks/`, etc.
- Conservadas: claves/secrets previamente listadas (`.env`, y cualquier archivo especial)

## Comandos de Uso

### Ejecutar todos los scrapers y consolidar
```bash
cd stock-analysis
.venv\Scripts\Activate.ps1
python scripts/run_all_scrapes.py
python scripts/aggregate_to_excel.py
python scripts/print_summary.py
```

### Correr las apps Flask
```bash
# Índice de tasas
python apps/plazos/app.py

# Comparador por plazo
python apps/plazos/app_tasas.py
```

## Buenas Prácticas Implementadas

1. **Separación de responsabilidades**: Scrapers, scripts, apps y datos en carpetas dedicadas.
2. **Escalabilidad**: Fácil agregar nuevos scrapers sin afectar estructura.
3. **Versionado limpio**: Datos descargados en `/raw`, procesados en `/processed`, evita duplicados `_normalized_normalized`.
4. **Portabilidad**: Paths relativos, fácil ejecutar desde cualquier terminal.
5. **Documentación**: README + ESTRUCTURA.md mantienen claridad.

## Próximos Pasos

1. Mover físicamente los archivos a sus nuevas carpetas (o usar scripts de copia).
2. Verificar que todos los imports de `sys.path` funcionen correctamente.
3. Limpiar archivos duplicados y antiguos backups.
4. Actualizar CI/CD si existe.
