import pandas as pd
import numpy as np
from pypfopt import EfficientFrontier, risk_models, expected_returns, BlackLittermanModel
from pypfopt.exceptions import OptimizationError
from sqlalchemy import create_engine, text
from bot.entities import GoalProfile, Portfolio, PortfolioAsset, PortfolioSummary, RiskLevel

import warnings
warnings.filterwarnings('ignore')


class PortfolioOptimizer:
    def __init__(self, db_url):
        self.engine = create_engine(db_url)
        self.risk_constraints = {
            RiskLevel.conservative.value: {'stocks_max': 0.3, 'single_max': 0.1, 'target_vol': 0.10},
            RiskLevel.moderate.value: {'stocks_max': 0.6, 'single_max': 0.15, 'target_vol': 0.15},
            RiskLevel.aggressive.value: {'stocks_max': 0.9, 'single_max': 0.2, 'target_vol': 0.25}
        }

    def get_key_rate(self):
        try:
            result = self.engine.execute(
                text("SELECT key_rate FROM macro ORDER BY date DESC LIMIT 1")
            )
            rate = result.scalar()
            return float(rate) / 100 if rate is not None else 0.17
        except Exception as e:
            print(f"Ошибка key_rate: {e}, используем 17%")
            return 0.17

    def get_inflation(self):
        try:
            result = self.engine.execute(
                text("SELECT inflation_cpi FROM macro ORDER BY date DESC LIMIT 1")
            )
            rate = result.scalar()
            return float(rate) / 100 if rate is not None else 0.10
        except Exception as e:
            print(f"Ошибка inflation: {e}, используем 10%")
            return 0.10

    def get_market_proxy(self):
        try:
            result = self.engine.execute(text("""
                SELECT ticker FROM instruments 
                WHERE type='stock' AND ticker IN ('IMOEX', 'SBER', 'GAZP', 'VTBM')
                ORDER BY FIELD(ticker, 'IMOEX', 'SBER', 'GAZP', 'VTBM') 
                LIMIT 1
            """))
            proxy = result.scalar()
            if proxy:
                print(f"Market proxy (индекс): {proxy}")
                return proxy
            
            # Fallback: топ по объёму торгов
            result = self.engine.execute(text("""
                SELECT p.ticker 
                FROM prices p JOIN instruments i ON p.ticker = i.ticker
                WHERE p.date = (SELECT MAX(date) FROM prices p2 WHERE p2.ticker = p.ticker)
                AND i.type = 'stock'
                GROUP BY p.ticker
                ORDER BY AVG(p.volume_shares * p.close_price) DESC
                LIMIT 1
            """))
            proxy = result.scalar() or 'SBER'
            print(f"Market proxy (ликвидность): {proxy}")
            return proxy
        except Exception as e:
            print(f"Market proxy error: {e}, используем SBER")
            return 'SBER'

    def _calculate_inflation_target(self, profile):
        inflation = self.get_inflation()
        return profile.target_amount * (1 + inflation) ** profile.term_years

    def get_assets(self, risk_level, limit = 30):
        query = """
        SELECT i.ticker, i.type, i.sector, 
               COALESCE(em.avg_return_5y, 0.08)/100 as mu, 
               COALESCE(em.volatility_5y, 0.20)/100 as sigma,
               COALESCE(em.dividend_yield, 0)/100 as div_yield
        FROM instruments i
        LEFT JOIN equity_metrics em ON i.ticker = em.ticker
        WHERE i.type = 'stock' 
        AND (em.avg_return_5y IS NOT NULL OR em.volatility_5y IS NOT NULL)
        ORDER BY COALESCE(em.avg_return_5y, 0) DESC 
        LIMIT :limit
        """
        assets = pd.read_sql_query(text(query), self.engine, params={'limit': limit})
        return assets.dropna(subset=['mu', 'sigma'])

    def get_prices(self, tickers):
        if not tickers:
            return pd.DataFrame()
        query = text("""
            SELECT ticker, date, close_price 
            FROM prices 
            WHERE ticker = ANY(:tickers) 
            AND close_price IS NOT NULL
            ORDER BY ticker, date
        """)
        df = pd.read_sql_query(query, self.engine, params={'tickers': tickers})
        prices = df.set_index('date').pivot(columns='ticker', values='close_price')
        return prices.dropna(axis=1, thresh=len(prices)*0.5)

    def calculate_capm_betas(self, tickers):
        market_proxy = self.get_market_proxy()
        
        try:
            prices = self.get_prices(tickers + [market_proxy])
            if market_proxy not in prices.columns:
                print(f"{market_proxy} недоступен, β=1.0 для всех")
                return {t: 1.0 for t in tickers}
            
            market_ret = np.log(prices[market_proxy] / prices[market_proxy].shift(1)).dropna()
            betas = {}
            
            for ticker in tickers:
                if ticker in prices.columns:
                    asset_ret = np.log(prices[ticker] / prices[ticker].shift(1)).dropna()
                    common_idx = market_ret.index.intersection(asset_ret.index)
                    
                    if len(common_idx) > 50:
                        cov = np.cov(asset_ret[common_idx], market_ret[common_idx])[0,1]
                        var_market = np.var(market_ret[common_idx])
                        betas[ticker] = cov / var_market if var_market > 0 else 1.0
                    else:
                        betas[ticker] = 1.0
                else:
                    betas[ticker] = 1.0
            
            return betas
        except Exception as e:
            print(f"Beta calculation failed: {e}")
            return {t: 1.0 for t in tickers}

    def optimize_markowitz(self, prices, assets, risk_level):
        if len(prices.columns) < 3:
            raise ValueError("Нужно минимум 3 акции для оптимизации")
            
        mu = expected_returns.mean_historical_return(prices)
        S = risk_models.CovarianceShrinkage(prices).ledoit_wolf()
        
        constraints = self.risk_constraints[risk_level.value]
        ef = EfficientFrontier(mu, S)
        
        ef.add_constraint(lambda w: np.sum(w) == 1)
        ef.add_constraint(lambda w: w >= 0)
        ef.add_constraint(lambda w: np.max(w) <= constraints['single_max'])
        
        try:
            ef.efficient_risk(constraints['target_vol'])
        except OptimizationError:
            print("target не достигнут, используем max_sharpe")
            ef.max_sharpe()
        
        weights = ef.clean_weights()
        risk_free_rate = self.get_key_rate()
        perf = ef.portfolio_performance(risk_free_rate=risk_free_rate)
        
        return {
            'weights': weights,
            'expected_return': perf[0],
            'volatility': perf[1],
            'sharpe': perf[2]
        }

    def optimize_black_litterman(self, prices, assets, profile):
        try:
            market_caps = pd.Series(1.0, index=prices.columns)
            user_views = profile.views or {}
            
            bl = BlackLittermanModel(prices, absolute_views=user_views, 
                                   market_caps=market_caps, risk_aversion=2.94)
            
            bl_mu = bl.bl_returns()
            bl_cov = bl.bl_cov()
            
            ef = EfficientFrontier(bl_mu, bl_cov)
            ef.add_constraint(lambda w: np.sum(w) == 1)
            ef.add_constraint(lambda w: w >= 0)
            ef.max_sharpe()
            
            weights = ef.clean_weights()
            risk_free_rate = self.get_key_rate()
            perf = ef.portfolio_performance(risk_free_rate=risk_free_rate)
            
            return {
                'weights': weights,
                'expected_return': perf[0],
                'volatility': perf[1],
                'sharpe': perf[2]
            }
        except Exception as e:
            print(f"BL failed: {e}, fallback to Markowitz")
            return self.optimize_markowitz(prices, assets, profile.risk_level)

    def optimize_bayesian(self, assets, profile):
        try:
            from bayes_opt import BayesianOptimization
            
            tickers = assets['ticker'].head(15).tolist()
            prices = self.get_prices(tickers)
            if len(prices.columns) < 5:
                print("Мало данных для Bayesian, используем Markowitz")
                return self.optimize_markowitz(prices, assets, profile.risk_level)
            
            mu = expected_returns.mean_historical_return(prices)
            S = risk_models.CovarianceShrinkage(prices).ledoit_wolf()
            
            def objective(**weights):
                w = np.array([weights.get(t, 0) for t in tickers])
                w = w / np.sum(w) if np.sum(w) > 0 else np.ones(len(w)) / len(w)
                
                port_return = mu.dot(w)
                port_vol = np.sqrt(w.T @ S @ w)
                
                # Бизнес-штрафы
                penalty = 0
                
                target_vol = self.risk_constraints[profile.risk_level.value]['target_vol']
                penalty += max(0, port_vol - target_vol) * 10
                
                sector_weights = assets[assets['ticker'].isin(tickers)].set_index('ticker')['sector']
                sector_alloc = {}
                for i, ticker in enumerate(tickers):
                    sector = sector_weights.get(ticker, 'other')
                    sector_alloc[sector] = sector_alloc.get(sector, 0) + w[i]
                penalty += max(0, max(sector_alloc.values()) - 0.25) * 20
                
                required_r = np.log(profile.target_amount / max(profile.initial_amount or 1, 1)) / profile.term_years
                penalty += max(0, required_r - port_return) * 5
                
                utility = port_return - 2 * port_vol - penalty
                return utility
            
            pbounds = {ticker: (0, 0.3) for ticker in tickers}
            optimizer = BayesianOptimization(f=objective, pbounds=pbounds, random_state=42)
            optimizer.maximize(init_points=10, n_iter=20)
            
            best_weights = optimizer.max['target']
            weights_dict = {tickers[i]: best_weights.get(tickers[i], 0) for i in range(len(tickers))}
            
            w_norm = np.array([weights_dict[t] for t in tickers])
            w_norm = w_norm / np.sum(w_norm)
            port_return = mu.dot(w_norm)
            port_vol = np.sqrt(w_norm.T @ S @ w_norm)
            
            print(f"Bayesian: utility={optimizer.max['target']['target']:.3f}")
            return {
                'weights': dict(zip(tickers, w_norm)),
                'expected_return': port_return,
                'volatility': port_vol,
                'sharpe': (port_return - self.get_key_rate()) / port_vol if port_vol > 0 else 0
            }
        except ImportError:
            print("bayes_opt не установлен, используем Markowitz")
        except Exception as e:
            print(f"Bayesian failed: {e}, fallback to Markowitz")
        
        tickers = assets['ticker'].head(15).tolist()
        prices = self.get_prices(tickers)
        return self.optimize_markowitz(prices, assets, profile.risk_level)

    def build_portfolio(self, profile, model_type = 'bayesian'):
        print(f"Оптимизация: {profile.goal}")
        print(f"Риск: {profile.risk_level}, Срок: {profile.term_years} лет")
        
        assets = self.get_assets(profile.risk_level)
        if len(assets) < 5:
            raise ValueError(f"Недостаточно данных: {len(assets)} акций (минимум 5)")
        
        print(f"Акций для анализа: {len(assets)}")
        tickers = assets['ticker'].tolist()
        prices = self.get_prices(tickers)
        
        key_rate = self.get_key_rate()
        inflation = self.get_inflation()
        print(f"Ставка ЦБ: {key_rate*100:.1f}% | Инфляция: {inflation*100:.1f}%")
        
        # Выбор модели
        if model_type == 'black_litterman':
            opt_result = self.optimize_black_litterman(prices, assets, profile)
        elif model_type == 'bayesian':
            opt_result = self.optimize_bayesian(assets, profile)
        else:
            opt_result = self.optimize_markowitz(prices, assets, profile.risk_level)
        
        # CAPM betas
        betas = self.calculate_capm_betas(tickers)
        
        # PortfolioAsset[]
        allocations = []
        total_weight = sum(opt_result['weights'].values())
        
        for ticker, raw_weight in opt_result['weights'].items():
            weight = raw_weight / total_weight if total_weight > 0 else 0
            if weight > 0.01:
                asset_row = assets[assets['ticker'] == ticker].iloc[0]
                allocations.append(PortfolioAsset(
                    ticker=ticker,
                    weight=weight,
                    expected_return=asset_row['mu'] * 100,
                    volatility=asset_row['sigma'] * 100,
                    sector=asset_row['sector'],
                    type='stock',
                    dividend_yield=asset_row['div_yield'] * 100
                ))
        
        summary = PortfolioSummary(
            total_return=opt_result['expected_return'] * 100,
            total_risk=opt_result['volatility'] * 100,
            sharpe_ratio=opt_result['sharpe']
        )
        
        portfolio = Portfolio(
            allocations=allocations,
            summary=summary.model_dump(),
            inflation_adjusted_target=self._calculate_inflation_target(profile),
            model_used=model_type,
            risk_level=profile.risk_level,
            betas=betas
        )
        
        print(f"Портфель: {len(allocations)} активов")
        print(f"Доходность: {summary.total_return:.1f}% | Риск: {summary.total_risk:.1f}%")
        print(f"Sharpe: {summary.sharpe_ratio:.2f}")
        
        return portfolio

