from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import time
import json
import random
from typing import List, Callable, Optional, Dict, Any


DATA_DIR_DEFAULT = Path("data")


def _mock_fetch(ticker: str, method: str, n: int = 100) -> List[Dict[str, Any]]:
    now = int(time.time())
    out = []
    for i in range(n):
        out.append({
            "timestamp": now - i * 60,
            "ticker": ticker,
            "method": method,
            "value": round(random.random() * 100, 4),
        })
    return out


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)


def _write_parquet(path: Path, data: List[Dict[str, Any]]) -> bool:
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
        table = pa.Table.from_pylist(data)
        pq.write_table(table, str(path))
        return True
    except Exception:
        return False


def _fetch_with_retries(fetch_fn: Callable, ticker: str, method: str, retries: int, backoff: float):
    attempt = 0
    while True:
        try:
            return fetch_fn(ticker, method)
        except Exception:
            attempt += 1
            if attempt > retries:
                raise
            time.sleep(backoff * (2 ** (attempt - 1)))


def pipeline(
    ticks: List[str],
    methods: List[str],
    out_dir: str = "data",
    use_mock: bool = True,
    workers: int = 4,
    retries: int = 3,
    backoff_factor: float = 1.0,
    force: bool = False,
):
    """Run pipeline for tickers and methods.

    If `use_mock` is True the pipeline generates fake data and doesn't require `mstarpy`.
    It writes JSON files under `out_dir/<TICKER>/<method>.json` and attempts to write
    a parquet file `<method>.parquet` if `pyarrow` is available.
    """
    out_path = Path(out_dir)
    tasks = []
    for t in ticks:
        for m in methods:
            tasks.append((t, m))

    def task_fn(ticker_method):
        ticker, method = ticker_method
        tdir = out_path / ticker
        tdir.mkdir(parents=True, exist_ok=True)
        json_path = tdir / f"{method}.json"
        parquet_path = tdir / f"{method}.parquet"
        if json_path.exists() and not force:
            return f"skip {ticker}/{method} (cached)"
        fetcher = _mock_fetch if use_mock else _real_fetch
        data = _fetch_with_retries(fetcher, ticker, method, retries, backoff_factor)
        _write_json(json_path, data)
        wrote_parquet = _write_parquet(parquet_path, data)
        return f"wrote {ticker}/{method}.json{' + parquet' if wrote_parquet else ''}"

    results = []
    if workers <= 1:
        for tm in tasks:
            results.append(task_fn(tm))
    else:
        with ThreadPoolExecutor(max_workers=workers) as ex:
            futures = {ex.submit(task_fn, tm): tm for tm in tasks}
            for f in as_completed(futures):
                results.append(f.result())

    return results


def _raise_missing(ticker: str, method: str):
    raise RuntimeError("No real fetcher implemented. Set use_mock=True or implement a fetcher.")


def _real_fetch(ticker: str, method: str):
    """Try to fetch real data using mstarpy if available, otherwise fallback to yfinance.

    Returns a list of dicts (or raises informative ImportError).
    """
    # Try mstarpy first
    try:
        import mstarpy
        # best-effort generic call: prefer `get`/`fetch`/`download` if available
        if hasattr(mstarpy, "fetch"):
            return mstarpy.fetch(ticker, method)
        if hasattr(mstarpy, "get"):
            return mstarpy.get(ticker, method)
        # fallback: try attribute named after method
        if hasattr(mstarpy, method):
            fn = getattr(mstarpy, method)
            return fn(ticker)
        # if none matched, raise to let fallback run
    except Exception:
        pass

    # Fallback to yfinance if installed
    try:
        import yfinance as yf
        t = yf.Ticker(ticker)
        if method == "analysisData":
            # return recent history as list of dicts
            df = t.history(period="1y")
            if df is None:
                return []
            df = df.reset_index()
            try:
                import pandas as pd
                for c in df.columns:
                    if pd.api.types.is_datetime64_any_dtype(df[c]):
                        df[c] = df[c].astype(str)
                return df.fillna("").to_dict(orient="records")
            except Exception:
                return df.fillna("").to_dict(orient="records")
        if method == "analysisReport":
            info = t.info if hasattr(t, "info") else {}
            return [info]
        if method.lower() in ("balancesheet","balance_sheet","balancesheets","balancedsheet") or method == "BalanceSheet":
            if hasattr(t, "balance_sheet"):
                bs = t.balance_sheet
                if bs is None:
                    return []
                try:
                    import pandas as pd
                    df = bs.reset_index().T
                    for c in df.columns:
                        if pd.api.types.is_datetime64_any_dtype(df[c]):
                            df[c] = df[c].astype(str)
                    return df.fillna("").to_dict(orient="records")
                except Exception:
                    try:
                        return bs.to_dict()
                    except Exception:
                        return []
        # generic: try common yfinance attributes
        for attr in ("financials", "cashflow", "earnings", "sustainability"):
            if method.lower() in attr or attr in method.lower():
                val = getattr(t, attr, None)
                try:
                    if val is None:
                        return []
                    return val.reset_index().fillna("").to_dict(orient="records")
                except Exception:
                    return [val]
        # last resort: return ticker info
        return [t.info if hasattr(t, "info") else {}]
    except ImportError:
        raise ImportError("mstarpy not found and yfinance not installed. Install one of them or set use_mock=True. Example: .venv\\Scripts\\python -m pip install mstarpy or yfinance")



def load_table(ticker: str, method: str, out_dir: str = "data"):
    p = Path(out_dir) / ticker / f"{method}.parquet"
    if p.exists():
        try:
            import pyarrow.parquet as pq
            return pq.read_table(str(p)).to_pandas()
        except Exception:
            pass
    j = Path(out_dir) / ticker / f"{method}.json"
    if j.exists():
        with j.open("r", encoding="utf-8") as fh:
            return json.load(fh)
    raise FileNotFoundError(f"No data for {ticker}/{method}")


if __name__ == "__main__":
    # quick manual smoke test when run directly
    sample = pipeline(["GOOG", "META"], ["analysisData"], use_mock=True, workers=2, force=False)
    for s in sample:
        print(s)
