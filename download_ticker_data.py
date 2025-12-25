"""Minimal placeholder module for `DownloadTickerData`.

You asked to remove all functions; this file now exposes the class
declarations only so you can paste functions into them one-by-one.
"""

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
import os
from pathlib import Path
from dotenv import load_dotenv

env_path = Path(__file__).parent / ".env"
if not env_path.exists():
    print(f"Warning: .env file not found at {env_path}")
load_dotenv(dotenv_path=env_path)

FINNHUB_API_KEY = os.getenv("FINNHUB_API_KEY")
ALPHAVANTAGE_API_KEY_1 = os.getenv("ALPHAVANTAGE_API_KEY_1")


@dataclass

class downloadTickerData:
    """
    Class to download ticker data from multiple sources based on a configuration file.
    """
    def __init__(self, ticker: str=None, start_date=None, end_date=None, metric: str = "all", category: str = "general", av_api_key: str = None, fh_api_key: str = None, out_path: str = f"data"):
        from datetime import datetime, timedelta
        # minimal init so orchestrate_sources can run
        self.ticker = ticker
        today = datetime.utcnow().date()
        if end_date is None:
            end_date = today
        if start_date is None:
            # user requested default is today-364
            start_date = today - timedelta(days=364)
        if isinstance(start_date, datetime):
            start_date = start_date.date()
        if isinstance(end_date, datetime):
            end_date = end_date.date()
        self.start_date = start_date
        self.end_date = end_date
        self.metric = metric
        self.category = category
        self.av_api_key = av_api_key
        self.fh_api_key = fh_api_key
        self.out_path = Path(out_path)
        self.out_path.mkdir(parents=True, exist_ok=True)
        self.finnhub_client = finnhub.Client(api_key=self.fh_api_key) if self.fh_api_key else None

    def last_quarter(self, quarter_date=None):
        """Devuelve el último cuarto completado en formato 'AAAANQ' (por ejemplo '2025Q3').

        Si `quarter_date` es None usa la fecha actual.
        """
        if quarter_date is None:
            quarter_date = datetime.date.today()

        year = quarter_date.year
        month = quarter_date.month
        q_current = (month - 1) // 3 + 1
        quarter_end_month = q_current * 3
        last_day = calendar.monthrange(year, quarter_end_month)[1]
        quarter_end_date = datetime.date(year, quarter_end_month, last_day)

        if quarter_date >= quarter_end_date:
            return f"{year}Q{q_current}"
        else:
            prev_q = q_current - 1
            if prev_q == 0:
                prev_q = 4
                year -= 1
            return f"{year}Q{prev_q}"
    
    def save_json(self, data: Dict[str, Any], filename: str, dir_path: str = None, indent: int = 2) -> Path:
        """
        Guarda un objeto JSON en la ruta especificada con la indentación dada.
        - data: diccionario u objeto serializable a JSON
        - filename: nombre de archivo (puede incluir o no .json)
        - dir_path: ruta de carpeta donde guardar; si no se proporciona se usa self.out_path
        - indent: número de espacios para la indentación en el archivo JSON
        Devuelve el Path del archivo guardado o None en caso de error.
        """
        target_dir = Path(dir_path) if dir_path else self.out_path
        try:
            target_dir.mkdir(parents=True, exist_ok=True)
            if not filename.lower().endswith(".json"):
                filename = f"{filename}.json"
            target_path = target_dir / filename
            with target_path.open("w", encoding="utf-8") as f:
                json.dump(data, f, indent=indent, ensure_ascii=False)
            return target_path
        except Exception as e:
            print(f"Error saving JSON to {target_dir}: {e}")
            return None
    
    def alphavantage_overview(self, av_api_key=None, ticker_name=None, url=None):
        if av_api_key is None:
            av_api_key = self.av_api_key
        if ticker_name is None:
            ticker_name = self.ticker
        if url is None:
            url = f"https://www.alphavantage.co/query?function=OVERVIEW&symbol={ticker_name}&apikey={av_api_key}"
        try:
            resp = requests.get(url)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:
            print(f"Error fetching Alphavantage overview data: {e}")
            return None
    
    def alphavantage_balance_sheet(self, av_api_key=None, ticker_name=None, url=None):
        if av_api_key is None:
            av_api_key = self.av_api_key
        if ticker_name is None:
            ticker_name = self.ticker
        if url is None:
            url = f"https://www.alphavantage.co/query?function=BALANCE_SHEET&symbol={ticker_name}&apikey={av_api_key}"
        try:
            resp = requests.get(url)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:
            print(f"Error fetching Alphavantage balance sheet data: {e}")
            return None
        
    def alphavantage_income_statement(self, av_api_key=None, ticker_name=None, url=None):
        if av_api_key is None:
            av_api_key = self.av_api_key
        if ticker_name is None:
            ticker_name = self.ticker
        if url is None:
            url = f"https://www.alphavantage.co/query?function=INCOME_STATEMENT&symbol={ticker_name}&apikey={av_api_key}"
        try:
            resp = requests.get(url)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:
            print(f"Error fetching Alphavantage income statement data: {e}")
            return None
        
    def alphavantage_cash_flow(self, av_api_key=None, ticker_name=None, url=None):
        if av_api_key is None:
            av_api_key = self.av_api_key
        if ticker_name is None:
            ticker_name = self.ticker
        if url is None:
            url = f"https://www.alphavantage.co/query?function=CASH_FLOW&symbol={ticker_name}&apikey={av_api_key}"
        try:
            resp = requests.get(url)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:
            print(f"Error fetching Alphavantage cash flow data: {e}")
            return None
        
    def alphavantage_earnings(self, av_api_key=None, ticker_name=None, url=None):
        if av_api_key is None:
            av_api_key = self.av_api_key
        if ticker_name is None:
            ticker_name = self.ticker
        if url is None:
            url = f"https://www.alphavantage.co/query?function=EARNINGS&symbol={ticker_name}&apikey={av_api_key}"
        try:
            resp = requests.get(url)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:
            print(f"Error fetching Alphavantage earnings data: {e}")
            return None
        
    def alphavantage_earnings_estimates(self, av_api_key=None, ticker_name=None, url=None):
        if av_api_key is None:
            av_api_key = self.av_api_key
        if ticker_name is None:
            ticker_name = self.ticker
        if url is None:
            url = f"https://www.alphavantage.co/query?function=EARNINGS_ESTIMATES&symbol={ticker_name}&apikey={av_api_key}"
        try:
            resp = requests.get(url)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:
            print(f"Error fetching Alphavantage earnings estimates data: {e}")
            return None
        
    def alphavantage_earnings_calendar(self, av_api_key=None, ticker_name=None, url=None):
        if av_api_key is None:
            av_api_key = self.av_api_key
        if ticker_name is None:
            ticker_name = self.ticker
        if url is None:
            url = f"https://www.alphavantage.co/query?function=EARNINGS_CALENDAR&symbol={ticker_name}&horizon=12month&apikey={av_api_key}"
        try:
            resp = requests.get(url)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:
            print(f"Error fetching Alphavantage earnings calendar data: {e}")
            return None
        
    def alphavantage_dividends(self, av_api_key=None, ticker_name=None, url=None):
        if av_api_key is None:
            av_api_key = self.av_api_key
        if ticker_name is None:
            ticker_name = self.ticker
        if url is None:
            url = f"https://www.alphavantage.co/query?function=DIVIDENDS&symbol={ticker_name}&horizon=12month&apikey={av_api_key}"
        try:
            resp = requests.get(url)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:
            print(f"Error fetching Alphavantage dividends data: {e}")
            return None
        
    def alphavantage_time_series_daily(self, av_api_key=None, ticker_name=None, url=None):
        if av_api_key is None:
            av_api_key = self.av_api_key
        if ticker_name is None:
            ticker_name = self.ticker
        if url is None:
            url = f"https://www.alphavantage.co/query?function=TIME_SERIES_DAILY&symbol={ticker_name}&outputsize=compact&apikey={av_api_key}"
        try:
            resp = requests.get(url)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:
            print(f"Error fetching Alphavantage time series daily data: {e}")
            return None
        
    def alphavantage_news_sentiment(self, av_api_key=None, ticker_name=None, url=None):
        if av_api_key is None:
            av_api_key = self.av_api_key
        if ticker_name is None:
            ticker_name = self.ticker
        if url is None:
            url = f"https://www.alphavantage.co/query?function=NEWS_SENTIMENT&tickers={ticker_name}&apikey={av_api_key}"
        try:
            resp = requests.get(url)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:
            print(f"Error fetching Alphavantage news sentiment data: {e}")
            return None
        
    def alphavantage_insider_transactions(self, av_api_key=None, ticker_name=None, url=None):
        if av_api_key is None:
            av_api_key = self.av_api_key
        if ticker_name is None:
            ticker_name = self.ticker
        if url is None:
            url = f"https://www.alphavantage.co/query?function=INSIDER_TRANSACTIONS&tickers={ticker_name}&apikey={av_api_key}"
        try:
            resp = requests.get(url)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:
            print(f"Error fetching Alphavantage insider transactions data: {e}")
            return None
        
    def alphavantage_earnings_call_transcript(self, av_api_key=None, ticker_name=None, url=None):
        if av_api_key is None:
            av_api_key = self.av_api_key
        if ticker_name is None:
            ticker_name = self.ticker
        if url is None:
            url = f"https://www.alphavantage.co/query?function=EARNINGS_CALL_TRANSCRIPT&tickers={ticker_name}&apikey={av_api_key}"
        try:
            resp = requests.get(url)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:
            print(f"Error fetching Alphavantage earnings call transcript data: {e}")
            return None
        
    def alphavantage_shares_outstanding(self, av_api_key=None, ticker_name=None, url=None):
        if av_api_key is None:
            av_api_key = self.av_api_key
        if ticker_name is None:
            ticker_name = self.ticker
        if url is None:
            url = f"https://www.alphavantage.co/query?function=SHARES_OUTSTANDING&tickers={ticker_name}&apikey={av_api_key}"
        try:
            resp = requests.get(url)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:
            print(f"Error fetching Alphavantage shares outstanding data: {e}")
            return None
        
    def finnhub_general_news(self, finnhub_client=None, ticker_name=None, category=None):
        if finnhub_client is None:
            finnhub_client = self.finnhub_client
        if ticker_name is None:
            ticker_name = self.ticker
        if category is None:
            category = self.category
        try:
            return finnhub_client.general_news(category=category, min_id=0)
        except requests.RequestException as e:
            print(f"Error fetching Finnhub general news data: {e}")
            return None
        
    def finnhub_company_news(self, finnhub_client=None, ticker_name=None, category=None, start_date=None, end_date=None):
        if finnhub_client is None:
            finnhub_client = self.finnhub_client
        if ticker_name is None:
            ticker_name = self.ticker
        if category is None:
            category = self.category
        if start_date is None:
            start_date = self.start_date
        if end_date is None:
            end_date = self.end_date
        try:
            return finnhub_client.company_news(symbol=ticker_name, _from=start_date, to=end_date)
        except requests.RequestException as e:
            print(f"Error fetching Finnhub general news data: {e}")
            return None
        
    def finnhub_company_basic_financials(self, finnhub_client=None, ticker_name=None, metric=None):
        if finnhub_client is None:
            finnhub_client = self.finnhub_client
        if ticker_name is None:
            ticker_name = self.ticker
        if metric is None:
            metric = self.metric
        try:
            return finnhub_client.company_basic_financials(symbol=ticker_name, metric=metric)
        except requests.RequestException as e:
            print(f"Error fetching Finnhub company basic financials data: {e}")
            return None
        
    def finnhub_stock_insider_sentiment(self, finnhub_client=None, ticker_name=None, start_date=None, end_date=None):
        if finnhub_client is None:
            finnhub_client = self.finnhub_client
        if ticker_name is None:
            ticker_name = self.ticker
        if start_date is None:
            start_date = self.start_date
        if end_date is None:
            end_date = self.end_date
        try:
            return finnhub_client.stock_insider_sentiment(symbol=ticker_name, _from=start_date, to=end_date)
        except requests.RequestException as e:
            print(f"Error fetching Finnhub stock insider sentiment data: {e}")
            return None
        
    def finnhub_recommendation_trends(self, finnhub_client=None, ticker_name=None):
        if finnhub_client is None:
            finnhub_client = self.finnhub_client
        if ticker_name is None:
            ticker_name = self.ticker
        try:
            return finnhub_client.recommendation_trends(symbol=ticker_name)
        except requests.RequestException as e:
            print(f"Error fetching Finnhub recommendation trends data: {e}")
            return None
        
    def finnhub_company_earnings(self, finnhub_client=None, ticker_name=None):
        if finnhub_client is None:
            finnhub_client = self.finnhub_client
        if ticker_name is None:
            ticker_name = self.ticker
        try:
            return finnhub_client.company_earnings(symbol=ticker_name)
        except requests.RequestException as e:
            print(f"Error fetching Finnhub company earnings data: {e}")
            return None
        
    def finnhub_earnings_calendar(self, finnhub_client=None, ticker_name=None, start_date=None, end_date=None):
        if finnhub_client is None:
            finnhub_client = self.finnhub_client
        if ticker_name is None:
            ticker_name = self.ticker
        if start_date is None:
            start_date = self.start_date
        if end_date is None:
            end_date = self.end_date
        try:
            return finnhub_client.earnings_calendar(_from=start_date, to=end_date, symbol=ticker_name, international=False)
        except requests.RequestException as e:
            print(f"Error fetching Finnhub company earnings data: {e}")
            return None
        

if __name__ == "__main__":
    download_ticker = downloadTickerData(ticker="META", av_api_key=ALPHAVANTAGE_API_KEY_1, fh_api_key=FINNHUB_API_KEY)
    download_ticker.out_path = download_ticker.out_path / download_ticker.ticker
    download_ticker.out_path.mkdir(parents=True, exist_ok=True)
    print(f"Downloading data for ticker {download_ticker.ticker}...")
    print(f"Output path: {download_ticker.out_path}")
    df_overview = download_ticker.alphavantage_overview()
    download_ticker.save_json(df_overview, filename="OVERVIEW", dir_path=download_ticker.out_path)
    df_balance_sheet = download_ticker.alphavantage_balance_sheet()
    download_ticker.save_json(df_balance_sheet, filename="BALANCE_SHEET", dir_path=download_ticker.out_path)
    df_income_statement = download_ticker.alphavantage_income_statement()
    download_ticker.save_json(df_income_statement, filename="INCOME_STATEMENT", dir_path=download_ticker.out_path)
    df_cash_flow = download_ticker.alphavantage_cash_flow()
    download_ticker.save_json(df_cash_flow, filename="CASH_FLOW", dir_path=download_ticker.out_path)
    df_earnings = download_ticker.alphavantage_earnings()
    download_ticker.save_json(df_earnings, filename="EARNINGS", dir_path=download_ticker.out_path)
    df_earnings_estimates = download_ticker.alphavantage_earnings_estimates()
    download_ticker.save_json(df_earnings_estimates, filename="EARNINGS_ESTIMATES", dir_path=download_ticker.out_path)
    df_earnings_calendar = download_ticker.alphavantage_earnings_calendar()
    download_ticker.save_json(df_earnings_calendar, filename="EARNINGS_CALENDAR", dir_path=download_ticker.out_path)
    df_dividends = download_ticker.alphavantage_dividends()
    download_ticker.save_json(df_dividends, filename="DIVIDENDS", dir_path=download_ticker.out_path)
    df_time_series_daily = download_ticker.alphavantage_time_series_daily()
    download_ticker.save_json(df_time_series_daily, filename="TIME_SERIES_DAILY", dir_path=download_ticker.out_path)
    df_news_sentiment = download_ticker.alphavantage_news_sentiment()
    download_ticker.save_json(df_news_sentiment, filename="NEWS_SENTIMENT", dir_path=download_ticker.out_path)
    df_insider_transactions = download_ticker.alphavantage_insider_transactions()
    download_ticker.save_json(df_insider_transactions, filename="INSIDER_TRANSACTIONS", dir_path=download_ticker.out_path)
    df_earnings_call_transcript = download_ticker.alphavantage_earnings_call_transcript()
    download_ticker.save_json(df_earnings_call_transcript, filename="EARNINGS_CALL_TRANSCRIPT", dir_path=download_ticker.out_path)
    df_shares_outstanding = download_ticker.alphavantage_shares_outstanding()
    download_ticker.save_json(df_shares_outstanding, filename="SHARES_OUTSTANDING", dir_path=download_ticker.out_path)
    finnhub_general_news = download_ticker.finnhub_general_news()
    download_ticker.save_json(finnhub_general_news, filename="GENERAL_NEWS", dir_path='data/general_news')
    finnhub_company_news = download_ticker.finnhub_company_news()
    download_ticker.save_json(finnhub_company_news, filename="COMPANY_NEWS", dir_path=download_ticker.out_path)
    finnhub_company_basic_financials = download_ticker.finnhub_company_basic_financials()
    download_ticker.save_json(finnhub_company_basic_financials, filename="BASIC_FINANCIALS", dir_path=download_ticker.out_path)
    finnhub_stock_insider_sentiment = download_ticker.finnhub_stock_insider_sentiment()
    download_ticker.save_json(finnhub_stock_insider_sentiment, filename="INSIDER_SENTIMENT", dir_path=download_ticker.out_path)
    finnhub_recommendation_trends = download_ticker.finnhub_recommendation_trends()
    download_ticker.save_json(finnhub_recommendation_trends, filename="RECOMMENDATION_TRENDS", dir_path=download_ticker.out_path)
    finnhub_company_earnings = download_ticker.finnhub_company_earnings()
    download_ticker.save_json(finnhub_company_earnings, filename="COMPANY_EARNINGS", dir_path=download_ticker.out_path)
    finnhub_earnings_calendar = download_ticker.finnhub_earnings_calendar()
    download_ticker.save_json(finnhub_earnings_calendar, filename="COMPANY_EARNINGS_CALENDAR", dir_path=download_ticker.out_path)
    print("Data downloaded.")

