from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Optional
from pathlib import Path
import json

app = FastAPI(title="Stock Analysis Data Server")

DATA_DIR = Path("data")


# Enable CORS so the static page can fetch the API easily
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Serve the static folder at /static
static_path = Path("static")
if static_path.exists():
    app.mount("/static", StaticFiles(directory=str(static_path)), name="static")


@app.get("/tickers", response_model=List[str])
def list_tickers():
    if not DATA_DIR.exists():
        return []
    ticks = [p.name for p in DATA_DIR.iterdir() if p.is_dir()]
    return ticks


@app.get("/tickers/{ticker}/methods", response_model=List[str])
def list_methods(ticker: str):
    tdir = DATA_DIR / ticker
    if not tdir.exists() or not tdir.is_dir():
        raise HTTPException(status_code=404, detail="Ticker not found")
    methods = []
    for f in tdir.iterdir():
        if f.is_file() and f.suffix == ".json":
            methods.append(f.stem)
    return methods


@app.get("/data/{ticker}/{method}")
def get_data(ticker: str, method: str, limit: Optional[int] = 50):
    path = DATA_DIR / ticker / f"{method}.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Data file not found")
    try:
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    # if data is a dict with list under a key, try to return list
    if isinstance(data, dict):
        # try common keys
        for key in ("data", "results", "rows", "rates", "items"):
            if key in data and isinstance(data[key], list):
                return JSONResponse(content={"items": data[key][:limit]})
        # fallback: return whole dict
        return JSONResponse(content={"items": [data]})
    if isinstance(data, list):
        return JSONResponse(content={"items": data[:limit]})
    return JSONResponse(content={"items": [data]})


@app.get("/raw/{ticker}/{method}")
def get_raw(ticker: str, method: str):
    path = DATA_DIR / ticker / f"{method}.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Data file not found")
    try:
        return JSONResponse(content=json.loads(path.read_text(encoding="utf-8")))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
