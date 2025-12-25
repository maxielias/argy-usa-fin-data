from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Any
import json
import requests
import finnhub
import pandas as pd
import numpy as np
import datetime
import calendar
from download_ticker_data import downloadTickerData

finnhub_client = downloadTickerData(fh_api_key="asd").finnhub_client

def finnhub_general_news(finnhub_client, category):
        try:
            return finnhub_client.general_news(category=category)
        except requests.RequestException as e:
            print(f"Error fetching Finnhub general news data: {e}")
            return None
        
general_news = finnhub_general_news(finnhub_client, category="general")
if general_news:
    out_dir = Path("data/general_news")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "GENERAL_NEWS.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(general_news, f, ensure_ascii=False, indent=4)
    print(f"Saved general news data to {out_path}")