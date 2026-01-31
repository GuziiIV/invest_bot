import pandas as pd
import numpy as np
from scipy.optimize import newton

def calculate_equity_metrics(prices_df, dividends_df):

    """Акции: доходность, волатильность, дивиденды"""

    metrics = []
    for ticker in prices_df['ticker'].unique():
        ticker_prices = prices_df[prices_df['ticker'] == ticker].sort_values('date')
        if len(ticker_prices) < 100: continue  # фильтр ликвидности
        
        # Лог-доходности
        returns = np.log(ticker_prices['close_price'] / ticker_prices['close_price'].shift(1)).dropna()
        avg_return = returns.mean() * 252 * 100  # годовая %
        vol = returns.std() * np.sqrt(252) * 100
        
        # Дивиденды
        ticker_divs = dividends_df[dividends_df['ticker'] == ticker]
        div_yield = ticker_divs['amount'].sum() / ticker_prices['close_price'].mean() * 100 if len(ticker_divs) else 0
        
        metrics.append({
            'ticker': ticker,
            'avg_return_5y': avg_return,
            'volatility_5y': vol,
            'dividend_yield': div_yield
        })
    return pd.DataFrame(metrics)

def calculate_ytm(coupon, face, price, maturity_years, freq=2, ticker=''):

    """YTM облигации"""

    metrics = []
    periods = maturity_years * freq
    coupon_per_period = (coupon / 100 * face) / freq
    
    def bond_price(ytm):
        ytm_per_period = ytm / 100 / freq
        pv_coupons = sum([coupon_per_period / (1 + ytm_per_period)**t for t in range(1, int(periods)+1)])
        pv_face = face / (1 + ytm_per_period)**periods
        return pv_coupons + pv_face - price
    
    ytm = newton(bond_price, 0.05) * 100  # начальное приближение 5%
    current_yield = (coupon / 100 * face) / price * 100

    metrics.append({
        'ticker': ticker,
        'ytm': ytm,                     
        'duration_years': maturity_years,
        'current_yield': current_yield
    })
    
    return pd.DataFrame(metrics)

