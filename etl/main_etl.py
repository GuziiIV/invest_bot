import os
import pandas as pd
from data_fetcher import MOEXFetcher
from metrics_calculator import calculate_equity_metrics, calculate_ytm
from sqlalchemy import create_engine

# Реализация обновления БД раз в неделю возможна через планировщик задач на уровне ОС (cron), в рамках проекта применять не стал.

def run_etl(): #db_url было
    # fetcher = MOEXFetcher(db_url)
    fetcher = MOEXFetcher()
    
    # Инструменты
    fetcher.fetch_instruments()
    
    # Акции
    stock_tickers = pd.read_sql(
        "SELECT ticker FROM instruments WHERE type='stock' LIMIT 50", 
        fetcher.engine
    )['ticker'].tolist()
    fetcher.fetch_prices(stock_tickers)
    fetcher.fetch_dividends(stock_tickers)

    # Облигации
    bond_tickers = pd.read_sql(
        "SELECT ticker FROM instruments WHERE type='bond' LIMIT 20", 
        fetcher.engine
    )['ticker'].tolist()
    
    fetcher.fetch_prices(bond_tickers) 
    fetcher.fetch_bond_params(bond_tickers)
    
    # Макро
    fetcher.fetch_cbr()
    
    # Метрики акций
    prices = pd.read_sql("SELECT * FROM prices", fetcher.engine)
    divs = pd.read_sql("SELECT * FROM dividends", fetcher.engine)
    equity_metrics = calculate_equity_metrics(prices, divs)
    equity_metrics['updated_at'] = pd.Timestamp.now()
    equity_metrics.to_sql('equity_metrics', fetcher.engine, if_exists='replace', index=False)

    # Метрики облигаций
    bonds_data = pd.read_sql("""
        SELECT b.ticker, b.coupon_rate, b.face_value, b.maturity_date, p.close_price as price
        FROM bonds b 
        JOIN prices p ON b.ticker = p.ticker 
        WHERE p.date = (SELECT MAX(date) FROM prices p2 WHERE p2.ticker = p.ticker)
        LIMIT 20
    """, fetcher.engine)
    
    bond_metrics_list = []
    for _, bond in bonds_data.iterrows():
        maturity_years = (bond['maturity_date'] - pd.Timestamp.now()).days / 365.25
        if maturity_years > 0:
            metrics = calculate_ytm(
                coupon=bond['coupon_rate'], 
                face=bond['face_value'],
                price=bond['price'],
                maturity_years=maturity_years,
                ticker=bond['ticker']
            )
            bond_metrics_list.append(metrics)
    
    if bond_metrics_list:
        bond_metrics = pd.concat(bond_metrics_list, ignore_index=True)
        bond_metrics['updated_at'] = pd.Timestamp.now()
        bond_metrics.to_sql('bond_metrics', fetcher.engine, if_exists='replace', index=False)

    
    print("ETL завершён!")


if __name__ == "__main__":
    run_etl()

# if __name__ == "__main__":
#     db_url = os.getenv('DB_URL')
#     run_etl(db_url)
