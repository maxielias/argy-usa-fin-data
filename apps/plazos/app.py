from flask import Flask, render_template, jsonify
from pathlib import Path
import json
import csv

app = Flask(__name__, template_folder='templates')

DATA_DIR = Path('data/processed')
JSON_DIR = DATA_DIR / 'json'
CSV_DIR = DATA_DIR / 'csv'


def load_all_rates():
    banks = []
    if not CSV_DIR.exists():
        return banks
    for csv_file in CSV_DIR.glob('*_rates.csv'):
        bank = csv_file.stem.replace('_rates','')
        rows = []
        # Intentar leer como UTF-8, si falla usar latin-1
        try:
            with csv_file.open(encoding='utf-8', errors='strict') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    rows.append(row)
        except Exception:
            try:
                with csv_file.open(encoding='latin-1', errors='replace') as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        rows.append(row)
            except Exception:
                # si no se puede leer, seguir al siguiente archivo
                continue
        banks.append({
            'bank': bank,
            'count': len(rows),
            'rates': rows
        })
    return banks

@app.route('/')
def index():
    banks = load_all_rates()
    total = sum(b['count'] for b in banks)
    return render_template('index.html', banks=banks, total=total)

@app.route('/api/rates')
def api_rates():
    return jsonify(load_all_rates())

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
from pathlib import Path
import json
import io
import base64
from typing import List, Dict, Optional
from flask import Flask, render_template_string, jsonify, url_for
from datetime import datetime, timedelta

DATA_PATH = Path("data/general_news/GENERAL_NEWS.json")

app = Flask(__name__)


def load_news() -> List[Dict[str, str]]:
    if not DATA_PATH.exists():
        return []
    try:
        raw = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    except Exception:
        return []
    out = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        headline = item.get("headline") or item.get("title") or ""
        summary = item.get("summary") or ""
        out.append({"headline": headline, "summary": summary})
    return out


def load_news_sentiment(ticker: str = "META") -> List[Dict[str, str]]:
    path = Path(f"data/{ticker}/NEWS_SENTIMENT.json")
    if not path.exists():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        feed = raw.get("feed") or []
    except Exception:
        return []

    items = []
    for item in feed:
        if not isinstance(item, dict):
            continue
        tickers = item.get("ticker_sentiment") or []
        if not isinstance(tickers, list):
            continue
        match = next((t for t in tickers if isinstance(t, dict) and t.get("ticker") == ticker), None)
        if not match:
            continue

        score = None
        try:
            score = float(match.get("ticker_sentiment_score", 0.0))
        except Exception:
            pass
        label = match.get("ticker_sentiment_label", "")
        title = item.get("title", "")
        summary = item.get("summary", "")
        url = item.get("url", "")

        published = None
        tp = item.get("time_published")
        if isinstance(tp, str) and len(tp) >= 8:
            try:
                published = datetime.strptime(tp[:8], "%Y%m%d").strftime("%Y-%m-%d")
            except Exception:
                published = tp

        color = "#0b7285"
        if "Bear" in label:
            color = "#dc2626"
        elif "Bull" in label:
            color = "#15803d"
        elif "Neutral" in label:
            color = "#64748b"

        score_display = f"{score:+.3f}" if score is not None else "N/A"

        items.append(
            {
                "title": title,
                "summary": summary,
                "score": score,
                "score_display": score_display,
                "label": label,
                "color": color,
                "url": url,
                "published": published,
            }
        )

    items.sort(key=lambda x: (x.get("score") is not None, x.get("score")), reverse=True)
    return items


def fetch_yahoo_history(ticker: str = "META", period: str = "1y"):
    """
    Intenta bajar history desde yfinance. Retorna un DataFrame o None si falla.
    """
    try:
        import yfinance as yf  # type: ignore
        import pandas as pd  # type: ignore
        t = yf.Ticker(ticker)
        df = t.history(period=period)
        if df is None or df.empty:
            return None
        # asegurarse de columnas esperadas y datetime index
        df = df.copy()
        if not isinstance(df.index, pd.DatetimeIndex):
            df.index = pd.to_datetime(df.index)
        return df
    except Exception:
        return None


def get_timeseries_df(ticker: str = "META", period: str = "1y"):
    """
    Obtiene DataFrame desde Yahoo. Devuelve (df, source) o (None, None).
    """
    df = fetch_yahoo_history(ticker, period=period)
    if df is not None:
        return df, "yahoo"
    return None, None


def compute_52_week_metrics_from_df(df, days: int = 364):
    """
    Calcula métricas usando un periodo de `days` (por defecto 364 días = 52 semanas).
    Usa la última fecha disponible como 'latest_date' (last available).
    """
    try:
        import pandas as pd  # type: ignore
        if not isinstance(df.index, pd.DatetimeIndex):
            df.index = pd.to_datetime(df.index)
        df = df.sort_index(ascending=True)

        latest_date = df.index[-1]
        latest_close = df["Close"].iloc[-1] if "Close" in df.columns else None

        target_start = latest_date - pd.Timedelta(days=days)

        window = df[df.index >= target_start]
        if window.empty:
            window = df

        start_date = window.index[0]
        start_close = window["Close"].iloc[0] if "Close" in window.columns else None
        max_price = window["High"].max() if "High" in window.columns else None
        min_price = window["Low"].min() if "Low" in window.columns else None

        change_pct = None
        if start_close not in (None, 0) and latest_close is not None:
            try:
                change_pct = (float(latest_close) - float(start_close)) / float(start_close) * 100.0
            except Exception:
                change_pct = None

        return {
            "period_start_date": start_date.strftime("%Y-%m-%d"),
            "close_start": start_close,
            "latest_date": latest_date.strftime("%Y-%m-%d"),
            "close_latest": latest_close,
            "change_pct": change_pct,
            "max_price": max_price,
            "min_price": min_price,
            "count_days": len(window),
        }
    except Exception:
        return None


def compute_income_return_and_cagr(ticker: str, years: int = 5):
    """Calcula retorno total y CAGR del netIncome sobre los últimos `years` años.
    Lee INCOME_STATEMENT.json y compara el netIncome más reciente con el de hace X años.
    Retorna dict con claves total_pct y cagr_pct (ambos en porcentaje) o None si falta data."""
    try:
        income_path = Path(f"data/{ticker}/INCOME_STATEMENT.json")
        if not income_path.exists():
            return None
        
        data = json.loads(income_path.read_text(encoding="utf-8"))
        annual_reports = data.get("annualReports", [])
        if not annual_reports or len(annual_reports) < 2:
            return None
        
        # Ordenar por fecha descendente (más reciente primero)
        annual_reports = sorted(
            annual_reports,
            key=lambda x: x.get("fiscalDateEnding", ""),
            reverse=True
        )
        
        # Último año disponible
        latest = annual_reports[0]
        latest_income_str = latest.get("netIncome")
        latest_date = latest.get("fiscalDateEnding")
        
        if not latest_income_str or latest_income_str == "None":
            return None
        latest_income = float(latest_income_str)
        
        # Buscar el año objetivo (hace X años)
        target_year = int(latest_date[:4]) - years
        start_report = None
        for report in annual_reports:
            report_year = int(report.get("fiscalDateEnding", "0000")[:4])
            if report_year == target_year:
                start_report = report
                break
        
        if not start_report:
            return None
        
        start_income_str = start_report.get("netIncome")
        start_date = start_report.get("fiscalDateEnding")
        
        if not start_income_str or start_income_str == "None":
            return None
        start_income = float(start_income_str)
        
        if start_income <= 0:
            return None
        
        # Calcular retorno total y CAGR
        total_return = (latest_income - start_income) / start_income
        cagr = (latest_income / start_income) ** (1 / years) - 1
        
        return {
            "total_pct": total_return * 100.0,
            "cagr_pct": cagr * 100.0,
            "start_income": start_income,
            "end_income": latest_income,
            "start_date": start_date,
            "end_date": latest_date,
        }
    except Exception as e:
        print(f"Error computing income return: {e}")
        return None


def compute_historical_pe(ticker: str = "META", years: int = 5):
    """Calcula el histórico de P/E ratio usando EPS reportados y precios de Yahoo Finance.
    
    Retorna dict con:
      - pe_current: P/E más reciente
      - pe_avg_5y: promedio P/E últimos 5 años
      - pe_min_5y: mínimo P/E últimos 5 años
      - pe_max_5y: máximo P/E últimos 5 años
      - history: lista de {date, close, eps, pe}
    
    Retorna None si falta data.
    """
    try:
        # Cargar EPS histórico
        earnings_path = Path(f"data/{ticker}/EARNINGS.json")
        if not earnings_path.exists():
            return None
        
        earnings_data = json.loads(earnings_path.read_text(encoding="utf-8"))
        quarterly = earnings_data.get("quarterlyEarnings", [])
        if not quarterly:
            return None
        
        # Obtener precios históricos de Yahoo
        df = fetch_yahoo_history(ticker, period="max")
        if df is None or df.empty:
            return None
        
        # Normalizar columnas
        if "Close" not in df.columns:
            if "close" in df.columns:
                df.rename(columns={"close": "Close"}, inplace=True)
            else:
                return None
        
        # Calcular P/E para cada trimestre
        pe_history = []
        for q in quarterly:
            reported_date_str = q.get("reportedDate")
            eps_str = q.get("reportedEPS")
            
            if not reported_date_str or not eps_str or eps_str == "None":
                continue
            
            try:
                eps = float(eps_str)
            except (ValueError, TypeError):
                continue
            
            # Excluir EPS negativos o cero (P/E no tiene sentido)
            if eps <= 0:
                continue
            
            # Buscar precio de cierre para esa fecha
            try:
                reported_date = datetime.strptime(reported_date_str, "%Y-%m-%d")
            except ValueError:
                continue
            
            # Si la fecha no existe (fin de semana/feriado), buscar siguiente día hábil
            close_price = None
            
            # Convertir reported_date a timestamp naive (sin zona horaria) para comparar
            import pandas as pd
            reported_timestamp = pd.Timestamp(reported_date).tz_localize(None)
            
            # Crear copia del DataFrame con índice sin zona horaria
            df_temp = df.copy()
            if hasattr(df_temp.index, 'tz') and df_temp.index.tz is not None:
                df_temp.index = df_temp.index.tz_localize(None)
            
            # Buscar la fecha exacta o la más cercana posterior
            try:
                if reported_timestamp in df_temp.index:
                    close_price = df_temp.loc[reported_timestamp, "Close"]
                else:
                    # Buscar siguiente día disponible
                    future_dates = df_temp[df_temp.index >= reported_timestamp]
                    if not future_dates.empty:
                        close_price = future_dates.iloc[0]["Close"]
            except Exception:
                # Si falla, intentar con fecha string
                try:
                    if reported_date_str in df_temp.index.astype(str):
                        close_price = df_temp.loc[reported_date_str, "Close"]
                except Exception:
                    continue
            
            if close_price is None or close_price <= 0:
                continue
            
            pe = close_price / eps
            
            pe_history.append({
                "date": reported_date_str,
                "close": float(close_price),
                "eps": eps,
                "pe": pe
            })
        
        if not pe_history:
            return None
        
        # Ordenar por fecha descendente (más reciente primero)
        pe_history.sort(key=lambda x: x["date"], reverse=True)
        
        # Filtrar últimos N años
        cutoff_date = datetime.now() - timedelta(days=years * 365)
        recent_pe = [item for item in pe_history if datetime.strptime(item["date"], "%Y-%m-%d") >= cutoff_date]
        
        if not recent_pe:
            recent_pe = pe_history  # Fallback: usar todo el histórico disponible
        
        # Calcular métricas
        pe_values = [item["pe"] for item in recent_pe]
        pe_current = pe_history[0]["pe"] if pe_history else None
        pe_avg_5y = sum(pe_values) / len(pe_values) if pe_values else None
        pe_min_5y = min(pe_values) if pe_values else None
        pe_max_5y = max(pe_values) if pe_values else None
        
        return {
            "pe_current": pe_current,
            "pe_avg_5y": pe_avg_5y,
            "pe_min_5y": pe_min_5y,
            "pe_max_5y": pe_max_5y,
            "history": pe_history
        }
    
    except Exception as e:
        print(f"Error computing historical P/E: {e}")
        return None


def plot_series_to_base64(df, title: str = "Close Price (YTD)"):
    """
    Genera un PNG en base64 con el gráfico de Close vs fecha usando backend 'Agg'.
    Soporta pandas DataFrame o cualquier objeto con index datetime-like y columna 'Close'/'close'.
    Eje X con meses abreviados en español (ene, feb, ...).
    Devuelve data-uri (str) o None en caso de error (y escribe traceback en consola).
    """
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt  # type: ignore
        import matplotlib.dates as mdates  # type: ignore
        import matplotlib.ticker as mticker  # <-- CORRECCIÓN: FuncFormatter está en ticker
        import traceback

        # Obtener series de fecha y close de forma defensiva
        try:
            import pandas as pd  # type: ignore
            is_pd = isinstance(df, pd.DataFrame) or isinstance(df, pd.Series)
        except Exception:
            pd = None
            is_pd = False

        # extraer index (fechas)
        if is_pd:
            try:
                idx = pd.to_datetime(df.index).to_pydatetime()
            except Exception:
                idx = [pd.to_datetime(d).to_pydatetime() for d in df.index]
        else:
            try:
                idx = list(df.index)
            except Exception:
                raise ValueError("El objeto pasado no tiene index reconocible.")

        # extraer columna Close (flexible)
        close_col = None
        if is_pd:
            for c in ("Close", "close"):
                if c in getattr(df, "columns", []):
                    close_col = c
                    break
            if close_col is None and isinstance(df, pd.Series):
                series_vals = df.values
            else:
                series_vals = df[close_col].values if close_col is not None else df.values
        else:
            try:
                series_vals = [r["Close"] if "Close" in r else (r.get("close") if isinstance(r, dict) else None) for r in df]
            except Exception:
                raise ValueError("No se pudo extraer la columna Close del objeto pasado.")

        # convertir valores a floats (defensivo)
        x = []
        y = []
        for dt, v in zip(idx, series_vals):
            try:
                # manejar numpy/pandas timestamps si existen
                if is_pd and hasattr(dt, "to_datetime64"):
                    try:
                        dt = pd.to_datetime(dt).to_pydatetime()
                    except Exception:
                        pass
                if isinstance(dt, str):
                    try:
                        from dateutil import parser as _parser
                        dt = _parser.parse(dt)
                    except Exception:
                        try:
                            dt = datetime.strptime(dt, "%Y-%m-%d")
                        except Exception:
                            continue
                if v is None:
                    continue
                val = float(str(v).replace(",", ""))
                x.append(dt)
                y.append(val)
            except Exception:
                continue

        if not x or not y:
            raise ValueError("No se obtuvieron datos válidos para graficar (x/y vacíos).")

        # Plot
        fig, ax = plt.subplots(figsize=(6, 3))
        ax.plot(x, y, linewidth=1.5, color="#0b7285", solid_capstyle="round")
        ax.set_title(title)
        ax.set_ylabel("Close Price (USD)")

        # Locator: un tick por mes (en fechas)
        ax.xaxis.set_major_locator(mdates.MonthLocator())

        # Formatter: meses en español abreviados
        month_map = {
            1: "ene", 2: "feb", 3: "mar", 4: "abr", 5: "may", 6: "jun",
            7: "jul", 8: "ago", 9: "sep", 10: "oct", 11: "nov", 12: "dic"
        }

        def month_formatter(x, pos=None):
            try:
                dt = mdates.num2date(x)
                return month_map.get(dt.month, dt.strftime("%b"))
            except Exception:
                return ""

        # Usar FuncFormatter desde matplotlib.ticker (corrección)
        ax.xaxis.set_major_formatter(mticker.FuncFormatter(month_formatter))

        for label in ax.get_xticklabels():
            label.set_rotation(0)
            label.set_ha("center")
        fig.autofmt_xdate()
        plt.tight_layout()

        # exportar a PNG en memoria
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=120, bbox_inches="tight")
        plt.close(fig)
        buf.seek(0)
        img_b64 = base64.b64encode(buf.read()).decode("ascii")
        return f"data:image/png;base64,{img_b64}"
    except Exception as e:
        print("plot_series_to_base64 ERROR:", type(e).__name__, e)
        import traceback
        traceback.print_exc()
        return None

@app.route("/")
def home():
    tpl = """
    <!doctype html>
    <html lang="es">
      <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width,initial-scale=1">
        <title>Stock Tools</title>
        <style>
          body{font-family:system-ui,Segoe UI,Arial;margin:24px;background:#f7fafc;color:#0f1720}
          .menu{display:flex;gap:20px;align-items:center}
          .card{background:#fff;border-radius:8px;padding:18px 22px;box-shadow:0 2px 8px rgba(2,6,23,0.06);min-width:220px;text-align:center}
          a.button{display:inline-block;text-decoration:none;color:#064e3b;background:#bbf7d0;padding:10px 14px;border-radius:8px;font-weight:600}
          h1{margin-bottom:12px}
        </style>
      </head>
      <body>
        <h1>Stock Tools</h1>
        <div class="menu">
          <div class="card">
            <h2>Stock Market News</h2>
            <p>Ver titulares y resúmenes de noticias relevantes.</p>
            <a class="button" href="{{ url_for('news') }}">Ir a News</a>
          </div>
          <div class="card">
            <h2>Stock Analyzer</h2>
            <p>Herramientas de análisis (por defecto: META)</p>
            <a class="button" href="{{ url_for('analyzer') }}">Ir al Analyzer</a>
          </div>
                    <div class="card">
                        <h2>Stock Valuation and Metric Guide (SVMG)</h2>
                        <p>Accede a la guía de valoración y métricas clave.</p>
                        <a class="button" href="{{ url_for('svmg') }}">Abrir SVMG</a>
                    </div>
        </div>
      </body>
    </html>
    """
    return render_template_string(tpl)


@app.route("/news")
def news():
    news = load_news()
    if not news:
        return "<p>No hay noticias disponibles.</p>", 200
    tpl = """
    <!doctype html>
    <html lang="es">
      <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width,initial-scale=1">
        <title>Titulares y resúmenes</title>
        <style>
          body{font-family:system-ui,Segoe UI,Arial;margin:24px;background:#f7fafc;color:#0f1720}
          .card{background:#fff;border-radius:8px;padding:16px;margin-bottom:12px;box-shadow:0 2px 6px rgba(0,0,0,0.06)}
          .headline{font-weight:700;margin-bottom:6px}
          .summary{color:#334155;margin-bottom:8px}
          .topbar{margin-bottom:18px}
          a.back{font-size:13px;color:#0b7285;text-decoration:none}
        </style>
      </head>
      <body>
        <div class="topbar">
          <a class="back" href="{{ url_for('home') }}">← Volver</a>
        </div>
        <h1>Titulares</h1>
        {% for n in news %}
          <article class="card">
            <div class="headline">{{ n.headline }}</div>
            <div class="summary">{{ n.summary }}</div>
          </article>
        {% endfor %}
      </body>
    </html>
    """
    return render_template_string(tpl, news=news)


@app.route("/svmg")
def svmg():
    ticker = "META"
    
    # Calcular P/E histórico
    pe_data = compute_historical_pe(ticker, years=5)
    
    # Si no hay datos de P/E, mostrar mensaje
    if not pe_data:
        tpl = """
        <!doctype html>
        <html lang="es">
            <head>
                <meta charset="utf-8">
                <meta name="viewport" content="width=device-width,initial-scale=1">
                <title>SVMG</title>
                <style>
                    body{font-family:system-ui,Segoe UI,Arial;margin:24px;background:#f7fafc;color:#0f1720}
                    .card{background:#fff;border-radius:10px;padding:18px 20px;box-shadow:0 2px 8px rgba(0,0,0,0.08);max-width:720px}
                    a.back{font-size:13px;color:#0b7285;text-decoration:none;display:inline-block;margin-bottom:16px}
                    h1{margin:0 0 12px 0}
                    p{color:#475569;line-height:1.6}
                </style>
            </head>
            <body>
                <a class="back" href="{{ url_for('home') }}">← Volver</a>
                <div class="card">
                    <h1>Stock Valuation and Metric Guide (SVMG)</h1>
                    <p>No se pudieron cargar los datos de valoración para {{ ticker }}.</p>
                </div>
            </body>
        </html>
        """
        return render_template_string(tpl, ticker=ticker)
    
    # Preparar datos para el template
    pe_current = pe_data.get("pe_current")
    pe_avg_5y = pe_data.get("pe_avg_5y")
    pe_min_5y = pe_data.get("pe_min_5y")
    pe_max_5y = pe_data.get("pe_max_5y")
    
    def fmt_num(x, decimals=2):
        if x is None:
            return "N/A"
        try:
            return f"{float(x):,.{decimals}f}"
        except Exception:
            return "N/A"
    
    pe_current_str = fmt_num(pe_current, 2)
    pe_avg_str = fmt_num(pe_avg_5y, 2)
    pe_min_str = fmt_num(pe_min_5y, 2)
    pe_max_str = fmt_num(pe_max_5y, 2)
    
    tpl = """
    <!doctype html>
    <html lang="es">
        <head>
            <meta charset="utf-8">
            <meta name="viewport" content="width=device-width,initial-scale=1">
            <title>SVMG — {{ ticker }}</title>
            <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
            <style>
                body{font-family:system-ui,Segoe UI,Arial;margin:24px;background:#f7fafc;color:#0f1720}
                .container{max-width:1200px;margin:0 auto}
                a.back{font-size:13px;color:#0b7285;text-decoration:none;display:inline-block;margin-bottom:16px}
                h1{margin:0 0 8px 0;font-size:28px}
                .subtitle{color:#64748b;margin-bottom:24px;font-size:14px}
                .box{background:#fff;border-radius:10px;padding:18px 20px;box-shadow:0 2px 8px rgba(0,0,0,0.08);margin-bottom:16px}
                .box h2{margin:0 0 16px 0;font-size:18px;color:#0f1720}
                .gauge-container{position:relative;width:100%;max-width:400px;margin:0 auto}
                canvas{max-width:100%}
                .metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px;margin-top:16px}
                .metric{text-align:center;padding:12px;background:#f8fafc;border-radius:8px}
                .metric-label{font-size:12px;color:#64748b;margin-bottom:4px}
                .metric-value{font-size:20px;font-weight:700;color:#0f1720}
            </style>
        </head>
        <body>
            <div class="container">
                <a class="back" href="{{ url_for('home') }}">← Volver</a>
                <h1>Stock Valuation and Metric Guide (SVMG)</h1>
                <div class="subtitle">Guía de valoración para {{ ticker }}</div>
                
                <div class="box">
                    <h2>P/E Ratio (TTM)</h2>
                    <div class="gauge-container">
                        <canvas id="peGauge"></canvas>
                    </div>
                    <div class="metrics">
                        <div class="metric">
                            <div class="metric-label">P/E Actual</div>
                            <div class="metric-value">{{ pe_current }}</div>
                        </div>
                        <div class="metric">
                            <div class="metric-label">Promedio 5Y</div>
                            <div class="metric-value">{{ pe_avg }}</div>
                        </div>
                        <div class="metric">
                            <div class="metric-label">Mínimo 5Y</div>
                            <div class="metric-value">{{ pe_min }}</div>
                        </div>
                        <div class="metric">
                            <div class="metric-label">Máximo 5Y</div>
                            <div class="metric-value">{{ pe_max }}</div>
                        </div>
                    </div>
                </div>
            </div>
            
            <script>
                const ctx = document.getElementById('peGauge');
                const peMin = {{ pe_min_raw }};
                const peMax = {{ pe_max_raw }};
                const peCurrent = {{ pe_current_raw }};
                const peAvg = {{ pe_avg_raw }};
                
                // Crear gauge semi-circular usando Chart.js doughnut
                new Chart(ctx, {
                    type: 'doughnut',
                    data: {
                        datasets: [{
                            data: [33, 33, 34], // tres segmentos (verde, amarillo, rojo)
                            backgroundColor: ['#15803d', '#eab308', '#dc2626'],
                            circumference: 180,
                            rotation: 270
                        }]
                    },
                    options: {
                        responsive: true,
                        maintainAspectRatio: true,
                        aspectRatio: 2,
                        plugins: {
                            legend: { display: false },
                            tooltip: { enabled: false }
                        }
                    }
                });
            </script>
        </body>
    </html>
    """
    return render_template_string(
        tpl,
        ticker=ticker,
        pe_current=pe_current_str,
        pe_avg=pe_avg_str,
        pe_min=pe_min_str,
        pe_max=pe_max_str,
        pe_current_raw=pe_current if pe_current else 0,
        pe_avg_raw=pe_avg_5y if pe_avg_5y else 0,
        pe_min_raw=pe_min_5y if pe_min_5y else 0,
        pe_max_raw=pe_max_5y if pe_max_5y else 0
    )


@app.route("/news-sentiment/<ticker>")
def news_sentiment(ticker: str):
        ticker = ticker.upper()
        items = load_news_sentiment(ticker)

        tpl = """
        <!doctype html>
        <html lang="es">
            <head>
                <meta charset="utf-8">
                <meta name="viewport" content="width=device-width,initial-scale=1">
                <title>Sentimiento de Noticias</title>
                <style>
                    body{font-family:system-ui,Segoe UI,Arial;margin:24px;background:#f7fafc;color:#0f1720}
                    .card{background:#fff;border-radius:10px;padding:16px 18px;margin-bottom:12px;box-shadow:0 2px 10px rgba(0,0,0,0.06);border:1px solid #e2e8f0}
                    .title{font-weight:700;margin-bottom:6px;color:#0f1720;text-decoration:none}
                    .summary{color:#334155;margin:8px 0 10px 0;line-height:1.5}
                    .meta{display:flex;gap:14px;align-items:center;font-size:13px;color:#64748b;flex-wrap:wrap}
                    .badge{display:inline-flex;align-items:center;gap:6px;padding:6px 10px;border-radius:999px;font-weight:600;font-size:13px;background:#eef2ff}
                    .score{font-weight:700;color:#0f1720}
                    .topbar{margin-bottom:18px;display:flex;justify-content:space-between;align-items:center}
                    a.back{font-size:13px;color:#0b7285;text-decoration:none}
                    .empty{color:#64748b;font-size:14px;margin-top:16px}
                </style>
            </head>
            <body>
                <div class="topbar">
                    <a class="back" href="{{ url_for('analyzer') }}">← Volver al Analyzer</a>
                    <a class="back" href="{{ url_for('home') }}">Inicio</a>
                </div>
                <h1>Sentimiento de Noticias — {{ ticker }}</h1>
                <p style="color:#64748b;margin-bottom:18px;">Notas ordenadas por puntaje de sentimiento para el ticker.</p>

                {% if items %}
                    {% for i in items %}
                        <article class="card">
                            <a class="title" href="{{ i.url }}" target="_blank" rel="noopener noreferrer">{{ i.title }}</a>
                            <div class="summary">{{ i.summary }}</div>
                            <div class="meta">
                                <span class="badge" style="color: {{ i.color }}; background: rgba(11,114,133,0.06);">{{ i.label or 'N/A' }}</span>
                                <span class="score">Puntaje: {{ i.score_display }}</span>
                                {% if i.published %}<span>Publicada: {{ i.published }}</span>{% endif %}
                            </div>
                        </article>
                    {% endfor %}
                {% else %}
                    <div class="empty">No se encontraron noticias con sentimiento para {{ ticker }}.</div>
                {% endif %}
            </body>
        </html>
        """
        return render_template_string(tpl, ticker=ticker, items=items)


@app.route("/analyzer")
def analyzer():
    ticker = "META"
    # intentar obtener DataFrame desde Yahoo (histórico máximo para calcular 10/5 años)
    df, source = get_timeseries_df(ticker, period="max")
    if df is None:
        return (
            "<p>No se pudo cargar datos desde Yahoo para ticker "
            f"<strong>{ticker}</strong>.</p>"
        ), 500

    # normalizar columnas
    try:
        import pandas as pd  # type: ignore
        cols_map = {}
        for c in df.columns:
            lc = c.lower()
            if "close" in lc:
                cols_map[c] = "Close"
            elif "high" in lc:
                cols_map[c] = "High"
            elif "low" in lc:
                cols_map[c] = "Low"
            elif "volume" in lc:
                cols_map[c] = "Volume"
        df = df.rename(columns=cols_map)
        for col in ("Close", "High", "Low", "Volume"):
            if col in df.columns:
                df[col] = pd.to_numeric(df[col].astype(str).str.replace(",", ""), errors="coerce")
        df = df.sort_index(ascending=True)
    except Exception:
        pass

    try:
        latest_date_dt = df.index[-1]
        latest_date = latest_date_dt.strftime("%Y-%m-%d")
    except Exception:
        latest_date_dt = None
        latest_date = None
    latest_close = df["Close"].iloc[-1] if "Close" in df.columns else None
    latest_vol = df["Volume"].iloc[-1] if "Volume" in df.columns else None

    # recortar 1 año para gráfico/52 semanas
    try:
        import pandas as pd  # type: ignore
        cutoff_1y = latest_date_dt - pd.Timedelta(days=364) if latest_date_dt is not None else None
        df_1y = df[df.index >= cutoff_1y] if cutoff_1y is not None else df
    except Exception:
        df_1y = df

    metrics = compute_52_week_metrics_from_df(df_1y, days=364)

    def fmt_num(x, decimals=2, is_int=False):
        try:
            if x is None:
                return None
            if is_int:
                return f"{int(float(x)):,}"
            return f"{float(x):,.{decimals}f}"
        except Exception:
            return str(x)

    def fmt_pct(x, decimals=2):
        try:
            if x is None:
                return None
            return f"{float(x):+.{decimals}f}%"
        except Exception:
            return None

    close_fmt = fmt_num(latest_close)
    vol_fmt = fmt_num(latest_vol, is_int=True)

    if metrics:
        period_start = metrics.get("period_start_date")
        close_start = fmt_num(metrics.get("close_start"))
        latest_m = metrics.get("latest_date")
        change_pct = metrics.get("change_pct")
        if change_pct is not None:
            try:
                change_pct = f"{float(change_pct):+.2f}%"
            except Exception:
                pass
        max_price = fmt_num(metrics.get("max_price"))
        min_price = fmt_num(metrics.get("min_price"))
    else:
        period_start = close_start = latest_m = change_pct = max_price = min_price = None

    # Retornos 10y y 5y basados en netIncome (sin dividendos)
    ret10 = compute_income_return_and_cagr(ticker, years=10)
    ret5 = compute_income_return_and_cagr(ticker, years=5)

    ret10_total = fmt_pct(ret10.get("total_pct")) if ret10 else None
    ret10_cagr = fmt_pct(ret10.get("cagr_pct")) if ret10 else None
    ret5_total = fmt_pct(ret5.get("total_pct")) if ret5 else None
    ret5_cagr = fmt_pct(ret5.get("cagr_pct")) if ret5 else None

    # Cargar datos financieros básicos
    financials_path = Path(f"data/{ticker}/BASIC_FINANCIALS.json")
    eps_ttm = forward_pe = eps_growth_3y = eps_growth_5y = None
    ev_fcf_ttm = None
    
    if financials_path.exists():
        try:
            financials = json.loads(financials_path.read_text(encoding="utf-8"))
            metric = financials.get("metric", {})
            eps_ttm = fmt_num(metric.get("epsTTM"))
            forward_pe = fmt_num(metric.get("forwardPE"))
            eps_growth_3y = fmt_num(metric.get("epsGrowth3Y"))
            eps_growth_5y = fmt_num(metric.get("epsGrowth5Y"))
            ev_fcf_ttm = fmt_num(metric.get("currentEv/freeCashFlowTTM"))
        except Exception as e:
            print(f"Error cargando BASIC_FINANCIALS.json: {e}")

    # Cargar datos de overview (analyst ratings, market cap, shares outstanding, price/sales, EV/FCF)
    overview_path = Path(f"data/{ticker}/OVERVIEW.json")
    rating_strong_buy = rating_buy = rating_hold = rating_sell = rating_strong_sell = None
    total_ratings = 0
    market_cap = shares_outstanding = price_to_sales = None
    
    if overview_path.exists():
        try:
            overview = json.loads(overview_path.read_text(encoding="utf-8"))
            rating_strong_buy = int(overview.get("AnalystRatingStrongBuy", 0))
            rating_buy = int(overview.get("AnalystRatingBuy", 0))
            rating_hold = int(overview.get("AnalystRatingHold", 0))
            rating_sell = int(overview.get("AnalystRatingSell", 0))
            rating_strong_sell = int(overview.get("AnalystRatingStrongSell", 0))
            total_ratings = rating_strong_buy + rating_buy + rating_hold + rating_sell + rating_strong_sell
            
            # Market cap (en USD)
            market_cap_val = overview.get("MarketCapitalization")
            if market_cap_val:
                try:
                    market_cap_billions = float(market_cap_val) / 1e9
                    market_cap = fmt_num(market_cap_billions, decimals=2)
                except Exception:
                    market_cap = None
            
            # Shares outstanding
            shares_outstanding_val = overview.get("SharesOutstanding")
            if shares_outstanding_val:
                try:
                    shares_billions = float(shares_outstanding_val) / 1e9
                    shares_outstanding = fmt_num(shares_billions, decimals=3)
                except Exception:
                    shares_outstanding = None
            
            # Price to Sales
            price_to_sales = fmt_num(overview.get("PriceToSalesRatioTTM"))
        except Exception as e:
            print(f"Error cargando OVERVIEW.json: {e}")

    # Cargar datos de recommendation trends
    recommendations_path = Path(f"data/{ticker}/RECOMMENDATION_TRENDS.json")
    rec_periods = []
    rec_strong_buy = []
    rec_buy = []
    rec_hold = []
    rec_sell = []
    rec_strong_sell = []
    
    if recommendations_path.exists():
        try:
            recommendations = json.loads(recommendations_path.read_text(encoding="utf-8"))
            # Ordenar por fecha (más antigua primero)
            recommendations = sorted(recommendations, key=lambda x: x.get("period", ""))
            
            for rec in recommendations:
                period = rec.get("period", "")
                if period:
                    # Convertir de YYYY-MM-DD a DD-MM-YYYY
                    try:
                        date_obj = datetime.strptime(period, "%Y-%m-%d")
                        formatted_date = date_obj.strftime("%d-%m-%Y")
                        rec_periods.append(formatted_date)
                    except:
                        rec_periods.append(period)
                else:
                    rec_periods.append("")
                
                rec_strong_buy.append(rec.get("strongBuy", 0))
                rec_buy.append(rec.get("buy", 0))
                rec_hold.append(rec.get("hold", 0))
                rec_sell.append(rec.get("sell", 0))
                rec_strong_sell.append(rec.get("strongSell", 0))
        except Exception as e:
            print(f"Error cargando RECOMMENDATION_TRENDS.json: {e}")

    # Preparar datos para Chart.js
    chart_dates = [d.strftime("%Y-%m-%d") for d in df_1y.index]
    chart_prices = df_1y["Close"].tolist()
    
    tpl = """
    <!doctype html>
    <html lang="es">
    <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width,initial-scale=1">
        <title>Stock Analyzer</title>
        <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
        <script src="https://cdn.jsdelivr.net/npm/chartjs-plugin-datalabels@2"></script>
        <style>
        * { box-sizing: border-box; }
        body {
            font-family: system-ui, Segoe UI, Arial;
            margin: 24px;
            background: #f7fafc;
            color: #0f1720;
        }
        .topbar {
            margin-bottom: 18px;
        }
        a.back {
            font-size: 13px;
            color: #0b7285;
            text-decoration: none;
        }
        h1 { margin-bottom: 12px; }
        .description { color: #64748b; font-size: 14px; margin-bottom: 24px; }
        .actions { margin-bottom: 16px; }
        .sentiment-btn {
            display: inline-block;
            padding: 10px 14px;
            background: #0b7285;
            color: #fff;
            text-decoration: none;
            border-radius: 8px;
            font-weight: 700;
            box-shadow: 0 2px 8px rgba(11, 114, 133, 0.18);
        }
        .sentiment-btn:hover { background: #095c68; }

        /* Layout principal con Grid */
        .container {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
            gap: 20px;
            margin-bottom: 20px;
        }

        /* El gráfico de precio ocupa toda la fila */
        .chart-section {
            grid-column: 1 / -1;
            background: #fff;
            border-radius: 8px;
            padding: 20px;
            box-shadow: 0 2px 8px rgba(2, 6, 23, 0.06);
        }

        /* El gráfico de recomendaciones NO ocupa toda la fila (comparte con box) */
        .chart-section.half-width {
            grid-column: auto;
        }

        .chart-section h2 {
            font-size: 16px;
            margin-top: 0;
            margin-bottom: 16px;
            color: #0f1720;
        }

        #chart-container, #recommendations-chart-container {
            position: relative;
            height: 400px;
            width: 100%;
        }

        /* Cajas de datos */
        .box {
            background: #fff;
            border-radius: 8px;
            padding: 20px;
            box-shadow: 0 2px 8px rgba(2, 6, 23, 0.06);
        }

        .label {
            color: #475569;
            font-size: 12px;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            margin-bottom: 4px;
        }

        .value {
            font-weight: 700;
            font-size: 24px;
            color: #0b7285;
            margin-bottom: 16px;
        }

        .value:last-child {
            margin-bottom: 0;
        }

        .small {
            font-size: 13px;
            color: #64748b;
        }

        /* Estilos para ratings */
        .rating-item {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 12px;
        }

        .rating-label {
            font-size: 13px;
            color: #64748b;
        }

        .rating-value {
            font-weight: 700;
            font-size: 18px;
            color: #0f1720;
        }

        .rating-bar {
            height: 6px;
            background: #e2e8f0;
            border-radius: 3px;
            margin-top: 4px;
            overflow: hidden;
        }

        .rating-fill {
            height: 100%;
            background: #0b7285;
            transition: width 0.3s ease;
        }

        /* Responsive */
        @media (max-width: 1024px) {
            .container {
            grid-template-columns: 1fr;
            }
            .chart-section {
            grid-column: 1;
            }
            #chart-container, #recommendations-chart-container {
                height: 300px;
            }
        }
        </style>
    </head>
    <body>
        <div class="topbar">
        <a class="back" href="{{ url_for('home') }}">← Volver</a>
        </div>

        <h1>Stock Analyzer — {{ ticker }}</h1>
        <div class="description">
        Fuente: <strong>{{ data_source }}</strong> | Período: <strong>1 año</strong>
        </div>

        <div class="actions">
            <a class="sentiment-btn" href="{{ url_for('news_sentiment', ticker=ticker) }}">Ver Sentimiento de Noticias</a>
        </div>

        <div class="container">
        <!-- Gráfico de precio en primera fila (full width) -->
        <div class="chart-section">
            <h2>Precio de cierre - Últimos 12 meses</h2>
            <div id="chart-container">
                <canvas id="priceChart"></canvas>
            </div>
        </div>

        <!-- Gráfico de recomendaciones + Box de Ratings lado a lado -->
        {% if rec_periods %}
        <div class="chart-section half-width">
            <h2>Tendencias de Recomendaciones de Analistas</h2>
            <div id="recommendations-chart-container">
                <canvas id="recommendationsChart"></canvas>
            </div>
        </div>
        
        <!-- Analyst Ratings Box (movido aquí para estar al lado del gráfico) -->
        <div class="box">
            <div class="label">Recomendaciones de Analistas</div>
            
            {% if total_ratings > 0 %}
            <div style="margin-top: 16px;">
                <div class="rating-item">
                    <span class="rating-label">Strong Buy</span>
                    <span class="rating-value" style="color: #15803d;">{{ rating_strong_buy }}</span>
                </div>
                <div class="rating-bar">
                    <div class="rating-fill" style="width: {{ (rating_strong_buy / total_ratings * 100) }}%; background: #15803d;"></div>
                </div>
            </div>

            <div style="margin-top: 12px;">
                <div class="rating-item">
                    <span class="rating-label">Buy</span>
                    <span class="rating-value" style="color: #16a34a;">{{ rating_buy }}</span>
                </div>
                <div class="rating-bar">
                    <div class="rating-fill" style="width: {{ (rating_buy / total_ratings * 100) }}%; background: #16a34a;"></div>
                </div>
            </div>

            <div style="margin-top: 12px;">
                <div class="rating-item">
                    <span class="rating-label">Hold</span>
                    <span class="rating-value" style="color: #ca8a04;">{{ rating_hold }}</span>
                </div>
                <div class="rating-bar">
                    <div class="rating-fill" style="width: {{ (rating_hold / total_ratings * 100) }}%; background: #ca8a04;"></div>
                </div>
            </div>

            <div style="margin-top: 12px;">
                <div class="rating-item">
                    <span class="rating-label">Sell</span>
                    <span class="rating-value" style="color: #dc2626;">{{ rating_sell }}</span>
                </div>
                <div class="rating-bar">
                    <div class="rating-fill" style="width: {{ (rating_sell / total_ratings * 100) }}%; background: #dc2626;"></div>
                </div>
            </div>

            <div style="margin-top: 12px;">
                <div class="rating-item">
                    <span class="rating-label">Strong Sell</span>
                    <span class="rating-value" style="color: #991b1b;">{{ rating_strong_sell }}</span>
                </div>
                <div class="rating-bar">
                    <div class="rating-fill" style="width: {{ (rating_strong_sell / total_ratings * 100) }}%; background: #991b1b;"></div>
                </div>
            </div>

            <div style="margin-top: 16px; padding-top: 12px; border-top: 1px solid #e2e8f0;">
                <div class="label">Total Analistas</div>
                <div class="value" style="font-size: 20px; margin-bottom: 0;">{{ total_ratings }}</div>
            </div>
            {% else %}
            <div class="small" style="margin-top: 12px;">
                No hay recomendaciones de analistas disponibles.
            </div>
            {% endif %}
        </div>
        {% endif %}

        <!-- Datos actuales -->
        <div class="box">
            <div class="label">Información Actual</div>
            
            <div style="margin-top: 12px;">
            <div class="label">Ticker</div>
            <div class="value">{{ ticker }}</div>
            </div>

            <div>
            <div class="label">Fecha</div>
            <div class="value">{{ latest_date }}</div>
            </div>

            <div>
            <div class="label">Precio (Close)</div>
            <div class="value">USD {{ close_fmt }}</div>
            </div>

            <div>
            <div class="label">Volumen</div>
            <div class="value">{{ vol_fmt }}</div>
            </div>
        </div>

        <!-- Métricas 52 semanas -->
        <div class="box">
            <div class="label">Métricas 52 Semanas</div>
            
            {% if period_start %}
            <div style="margin-top: 12px;">
                <div class="label">Precio {{ period_start }}</div>
                <div class="value">USD {{ close_start }}</div>
            </div>

            <div>
                <div class="label">Variación YTD</div>
                <div class="value" style="color: {% if change_pct and '+' in change_pct %}#15803d{% else %}#dc2626{% endif %};">
                {{ change_pct }}
                </div>
            </div>

            <div>
                <div class="label">Máximo (52 sem)</div>
                <div class="value">USD {{ max_price }}</div>
            </div>

            <div>
                <div class="label">Mínimo (52 sem)</div>
                <div class="value">USD {{ min_price }}</div>
            </div>
            {% else %}
            <div class="small" style="margin-top: 12px;">
                No hay datos disponibles para calcular métricas 52 semanas.
            </div>
            {% endif %}
        </div>

        <!-- Crecimiento de Ingresos Netos (sin dividendos) -->
        <div class="box">
            <div class="label">Crecimiento de Ingresos Netos</div>
            {% if ret10_total or ret10_cagr or ret5_total or ret5_cagr %}
            <div style="margin-top: 12px;">
                <div class="label">Ganancia últimos 10 años</div>
                <div class="value">{{ ret10_total if ret10_total else 'N/A' }}</div>
            </div>

            <div>
                <div class="label">CAGR 10 años</div>
                <div class="value">{{ ret10_cagr if ret10_cagr else 'N/A' }}</div>
            </div>

            <div>
                <div class="label">Ganancia últimos 5 años</div>
                <div class="value">{{ ret5_total if ret5_total else 'N/A' }}</div>
            </div>

            <div>
                <div class="label">CAGR 5 años</div>
                <div class="value">{{ ret5_cagr if ret5_cagr else 'N/A' }}</div>
            </div>
            {% else %}
            <div class="small" style="margin-top: 12px;">
                No hay datos suficientes para calcular crecimiento de ingresos netos.
            </div>
            {% endif %}
        </div>

        <!-- Indicadores Financieros -->
        <div class="box">
            <div class="label">Indicadores Financieros</div>
            
            {% if eps_ttm or forward_pe or eps_growth_3y or eps_growth_5y %}
            <div style="margin-top: 12px;">
                <div class="label">EPS (TTM)</div>
                <div class="value">{{ eps_ttm if eps_ttm else 'N/A' }}</div>
            </div>

            <div>
                <div class="label">Forward P/E</div>
                <div class="value">{{ forward_pe if forward_pe else 'N/A' }}</div>
            </div>

            <div>
                <div class="label">Crecimiento EPS 3Y</div>
                <div class="value">{{ eps_growth_3y }}%</div>
            </div>

            <div>
                <div class="label">Crecimiento EPS 5Y</div>
                <div class="value">{{ eps_growth_5y }}%</div>
            </div>
            {% else %}
            <div class="small" style="margin-top: 12px;">
                No hay datos financieros disponibles.
            </div>
            {% endif %}
        </div>

        <!-- Valuación y Estructura de Capital -->
        <div class="box">
            <div class="label">Valuación y Estructura</div>
            
            {% if market_cap or shares_outstanding or price_to_sales or ev_fcf_ttm %}
            <div style="margin-top: 12px;">
                <div class="label">Capitalización Bursátil</div>
                <div class="value">{{ market_cap if market_cap else 'N/A' }} B USD</div>
            </div>

            <div>
                <div class="label">Acciones en Circulación</div>
                <div class="value">{{ shares_outstanding if shares_outstanding else 'N/A' }} B</div>
            </div>

            <div>
                <div class="label">Price/Sales (TTM)</div>
                <div class="value">{{ price_to_sales if price_to_sales else 'N/A' }}</div>
            </div>

            <div>
                <div class="label">EV / Free Cash Flow (TTM)</div>
                <div class="value">{{ ev_fcf_ttm if ev_fcf_ttm else 'N/A' }}</div>
            </div>
            {% else %}
            <div class="small" style="margin-top: 12px;">
                No hay datos de valuación disponibles.
            </div>
            {% endif %}
        </div>
        </div>

        <script>
        // Gráfico de precio
        const ctx = document.getElementById('priceChart').getContext('2d');
        const chart = new Chart(ctx, {
            type: 'line',
            data: {
                labels: {{ chart_dates | tojson }},
                datasets: [{
                    label: 'Precio de Cierre (USD)',
                    data: {{ chart_prices | tojson }},
                    borderColor: '#0b7285',
                    backgroundColor: 'rgba(11, 114, 133, 0.05)',
                    borderWidth: 2,
                    fill: true,
                    tension: 0.4,
                    pointRadius: 0,
                    pointHoverRadius: 6,
                    pointBackgroundColor: '#0b7285',
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        display: true,
                        labels: {
                            font: { size: 12 },
                            color: '#475569'
                        }
                    },
                    tooltip: {
                        backgroundColor: 'rgba(0, 0, 0, 0.8)',
                        titleColor: '#fff',
                        bodyColor: '#fff',
                        borderColor: '#0b7285',
                        borderWidth: 1,
                        padding: 12,
                        displayColors: false,
                        callbacks: {
                            label: function(context) {
                                return 'USD ' + context.parsed.y.toFixed(2);
                            }
                        }
                    }
                },
                scales: {
                    y: {
                        beginAtZero: false,
                        grid: { color: 'rgba(0, 0, 0, 0.05)' },
                        ticks: { 
                            color: '#64748b',
                            callback: function(value) {
                                return '$' + value.toFixed(0);
                            }
                        }
                    },
                    x: {
                        grid: { display: false },
                        ticks: { color: '#64748b' }
                    }
                }
            }
        });

        {% if rec_periods %}
        // Gráfico de recomendaciones (barras apiladas)
        const ctxRec = document.getElementById('recommendationsChart').getContext('2d');
        const recChart = new Chart(ctxRec, {
            type: 'bar',
            data: {
                labels: {{ rec_periods | tojson }},
                datasets: [
                    {
                        label: 'Strong Buy',
                        data: {{ rec_strong_buy | tojson }},
                        backgroundColor: '#15803d',
                        borderColor: '#15803d',
                        borderWidth: 1
                    },
                    {
                        label: 'Buy',
                        data: {{ rec_buy | tojson }},
                        backgroundColor: '#16a34a',
                        borderColor: '#16a34a',
                        borderWidth: 1
                    },
                    {
                        label: 'Hold',
                        data: {{ rec_hold | tojson }},
                        backgroundColor: '#ca8a04',
                        borderColor: '#ca8a04',
                        borderWidth: 1
                    },
                    {
                        label: 'Sell',
                        data: {{ rec_sell | tojson }},
                        backgroundColor: '#dc2626',
                        borderColor: '#dc2626',
                        borderWidth: 1
                    },
                    {
                        label: 'Strong Sell',
                        data: {{ rec_strong_sell | tojson }},
                        backgroundColor: '#991b1b',
                        borderColor: '#991b1b',
                        borderWidth: 1
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        display: true,
                        position: 'top',
                        labels: {
                            font: { size: 11 },
                            color: '#475569',
                            padding: 10,
                            usePointStyle: true
                        }
                    },
                    tooltip: {
                        backgroundColor: 'rgba(0, 0, 0, 0.8)',
                        titleColor: '#fff',
                        bodyColor: '#fff',
                        borderColor: '#0b7285',
                        borderWidth: 1,
                        padding: 12
                    },
                    datalabels: {
                        color: '#fff',
                        font: {
                            weight: 'bold',
                            size: 10
                        },
                        formatter: function(value) {
                            return value > 0 ? value : '';
                        }
                    }
                },
                scales: {
                    y: {
                        stacked: true,
                        beginAtZero: true,
                        grid: { color: 'rgba(0, 0, 0, 0.05)' },
                        ticks: { 
                            color: '#64748b',
                            stepSize: 10
                        },
                        title: {
                            display: true,
                            text: 'Número de Analistas',
                            color: '#64748b',
                            font: { size: 12 }
                        }
                    },
                    x: {
                        stacked: true,
                        grid: { display: false },
                        ticks: { 
                            color: '#64748b',
                            maxRotation: 45,
                            minRotation: 45
                        }
                    }
                }
            }
        });
        {% endif %}
        </script>
    </body>
    </html>
    """
    return render_template_string(
        tpl,
        ticker=ticker,
        data_source=source,
        latest_date=latest_date,
        close_fmt=close_fmt,
        vol_fmt=vol_fmt,
        period_start=period_start,
        latest_m=latest_m,
        close_start=close_start,
        change_pct=change_pct,
        max_price=max_price,
        min_price=min_price,
        chart_dates=chart_dates,
        chart_prices=chart_prices,
        eps_ttm=eps_ttm,
        forward_pe=forward_pe,
        eps_growth_3y=eps_growth_3y,
        eps_growth_5y=eps_growth_5y,
        ret10_total=ret10_total,
        ret10_cagr=ret10_cagr,
        ret5_total=ret5_total,
        ret5_cagr=ret5_cagr,
        market_cap=market_cap,
        shares_outstanding=shares_outstanding,
        price_to_sales=price_to_sales,
        ev_fcf_ttm=ev_fcf_ttm,
        rating_strong_buy=rating_strong_buy,
        rating_buy=rating_buy,
        rating_hold=rating_hold,
        rating_sell=rating_sell,
        rating_strong_sell=rating_strong_sell,
        total_ratings=total_ratings,
        rec_periods=rec_periods,
        rec_strong_buy=rec_strong_buy,
        rec_buy=rec_buy,
        rec_hold=rec_hold,
        rec_sell=rec_sell,
        rec_strong_sell=rec_strong_sell,
    )


@app.route("/api/headers-summaries")
def api_headers_summaries():
    news = load_news()
    return jsonify(news)


@app.route("/api/meta/<ticker>/latest")
def api_meta_latest(ticker: str):
    # intenta obtener desde yahoo
    try:
        df, source = get_timeseries_df(ticker.upper(), period="1y")
        if df is None:
            return jsonify({"error": "not found"}), 404
        latest_date = df.index[-1].strftime("%Y-%m-%d")
        close = df["Close"].iloc[-1] if "Close" in df.columns else None
        vol = df["Volume"].iloc[-1] if "Volume" in df.columns else None
        return jsonify({"ticker": ticker.upper(), "date": latest_date, "close": str(close), "volume": str(vol), "source": source})
    except Exception:
        return jsonify({"error": "internal error"}), 500


if __name__ == "__main__":
    items = load_news()
    if not items:
        print("No hay noticias disponibles en", DATA_PATH)
    else:
        print(f"Cargando {len(items)} items desde {DATA_PATH}:")
    app.run(host="0.0.0.0", port=5000, debug=True)