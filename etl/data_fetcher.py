import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import requests
import pandas as pd
from datetime import datetime, timedelta
from database import engine
from dotenv import load_dotenv
from xml.etree import ElementTree as ET

load_dotenv()

class MOEXFetcher:
    BASE_URL = "https://iss.moex.com/iss"
    
    def __init__(self): #, db_url
        self.engine = engine

    def _get_json(self, endpoint, params=None):
        url = f"{self.BASE_URL}/{endpoint}.json"
        response = requests.get(url, params=params, timeout=10)
        return response.json()

    # def fetch_instruments(self):
    #     """Список акций и облигаций MOEX"""
    #     print("Загрузка инструментов")
        
    #     # Акции TQBR
    #     shares = self._get_json(
    #         "engines/stock/markets/shares/boards/TQBR/securities",
    #         {'securities.columns': 'SECID,SHORTNAME,SECTORNAME,CURRENCYID'}
    #     )
    #     df_shares = pd.DataFrame(shares['securities']['data'], 
    #                            columns=shares['securities']['columns'])
    #     df_shares = df_shares.rename({
    #         'SECID': 'ticker', 'SHORTNAME': 'name', 
    #         'SECTORNAME': 'sector', 'CURRENCYID': 'currency'
    #     }, axis=1)
    #     df_shares['type'] = 'stock'
        
    #     # Облигации TQOB
    #     bonds = self._get_json(
    #         "engines/stock/markets/bonds/boards/TQOB/securities",
    #         {'securities.columns': 'SECID,SHORTNAME,SECTORNAME,CURRENCYID'}
    #     )
    #     df_bonds = pd.DataFrame(bonds['securities']['data'], 
    #                           columns=bonds['securities']['columns'])
    #     df_bonds = df_bonds.rename({
    #         'SECID': 'ticker', 'SHORTNAME': 'name', 
    #         'SECTORNAME': 'sector', 'CURRENCYID': 'currency'
    #     }, axis=1)
    #     df_bonds['type'] = 'bond'
        
    #     # Объединяем
    #     instruments_all = pd.concat([df_shares, df_bonds], ignore_index=True)
    #     instruments_all.to_sql('instruments', self.engine, if_exists='replace', index=False)
    #     print(f"Загружено {len(instruments_all)} инструментов")

    def fetch_instruments(self):
        """Загрузка инструментов"""
        print("Загрузка инструментов")
        
        # Акции TQBR
        shares_data = self._get_json(
            "engines/stock/markets/shares/boards/TQBR/securities",
            {'securities.columns': 'SECID,SHORTNAME,SECTORNAME,CURRENCYID'}
        )
            
        df_shares = pd.DataFrame(shares_data['securities']['data'], 
                            columns=shares_data['securities']['columns'])
        df_shares = df_shares.rename({
            'SECID': 'ticker', 'SHORTNAME': 'name', 
            'SECTORNAME': 'sector', 'CURRENCYID': 'currency'
        }, axis=1)
        df_shares['type'] = 'stock'
        
        # Облигации TQOB
        bonds_data = self._get_json(
            "engines/stock/markets/bonds/boards/TQOB/securities",
            {'securities.columns': 'SECID,SHORTNAME,LISTNAME,CURRENCYID'}
        )
        
        df_bonds = pd.DataFrame(bonds_data['securities']['data'], 
                                columns=bonds_data['securities']['columns'])
        df_bonds = df_bonds.rename({
                'SECID': 'ticker', 'SHORTNAME': 'name', 
                'LISTNAME': 'sector', 'CURRENCYID': 'currency'
            }, axis=1)
        df_bonds['type'] = 'bond'
        
        instruments_all = pd.concat([df_shares, df_bonds], ignore_index=True)
        instruments_all = instruments_all.drop_duplicates(subset=['ticker'], keep='last')
        
        # print(f"Найдено уникальных тикеров: {len(instruments_all)}")
        existing_tickers = pd.read_sql("SELECT ticker FROM instruments", self.engine)['ticker'].tolist()
        new_instruments = instruments_all[~instruments_all['ticker'].isin(existing_tickers)]
        
        if not new_instruments.empty:
            new_instruments.to_sql('instruments', self.engine, if_exists='append', index=False)
            print(f"Добавлено новых инструментов: {len(new_instruments)}")
        else:
            print("Все инструменты уже есть в БД")

    # def fetch_prices(self, tickers, years=5):
    #     """Исторические цены"""
    #     end_date = datetime.now().strftime('%Y-%m-%d')
    #     start_date = (datetime.now() - timedelta(days=years*365)).strftime('%Y-%m-%d')
        
    #     print(f"Загрузка цен для {len(tickers)} тикеров")
    #     for ticker in tickers[:50]:
    #         try:
    #             # Проверяем тип инструмента
    #             instrument_info = pd.read_sql(
    #                 f"SELECT type FROM instruments WHERE ticker='{ticker}' LIMIT 1", 
    #                 self.engine
    #             )
    #             if instrument_info.empty:
    #                 continue
                
    #             instr_type = instrument_info['type'].iloc[0]
    #             market = 'shares' if instr_type == 'stock' else 'bonds'
    #             board = 'TQBR' if instr_type == 'stock' else 'TQOB'
                
    #             # Цены
    #             prices = self._get_json(
    #                 f"engines/stock/markets/{market}/boards/{board}/securities/{ticker}/candles",
    #                 {'from': start_date, 'till': end_date}
    #             )
                
    #             if prices['candles']['data']:
    #                 df = pd.DataFrame(prices['candles']['data'], 
    #                                 columns=prices['candles']['columns'])
    #                 df['ticker'] = ticker
    #                 df['date'] = pd.to_datetime(df['begin']).dt.date
    #                 df = df[['ticker', 'date', 'close']].rename(
    #                     columns={'close': 'close_price'}
    #                 )
    #                 df.to_sql('prices', self.engine, if_exists='append', index=False)
    #                 print(f"{ticker}: {len(df)} дней")
    #         except Exception as e:
    #             print(f"{ticker}: {e}")

    def fetch_prices(self, limit=50):
        """Исторические цены"""
        print("Загрузка исторических цен")

        if isinstance(limit, list):
            limit = len(limit)
        
        
        tickers_df = pd.read_sql(
            "SELECT ticker, type FROM instruments LIMIT %d" % limit, 
            self.engine
        )
        
        end_date = datetime.now().strftime('%Y-%m-%d')
        start_date = (datetime.now() - timedelta(days=2*365)).strftime('%Y-%m-%d')
        
        for _, instr in tickers_df.iterrows():
            ticker = instr['ticker']
            instr_type = instr['type']
            
            try:
                market = 'shares' if instr_type == 'stock' else 'bonds'
                board = 'TQBR' if instr_type == 'stock' else 'TQOB'
                
                prices_data = self._get_json(
                    f"engines/stock/markets/{market}/boards/{board}/securities/{ticker}/candles",
                    {'from': start_date, 'till': end_date}
                )
                
                if prices_data and prices_data.get('candles', {}).get('data'):
                    df = pd.DataFrame(prices_data['candles']['data'], 
                                    columns=prices_data['candles']['columns'])
                    
                    if not df.empty and 'close' in df.columns:
                        df['ticker'] = ticker
                        df['date'] = pd.to_datetime(df['begin']).dt.date
                        df = df[['ticker', 'date', 'close']].rename(columns={'close': 'close_price'})
                        
                        df = df.drop_duplicates(subset=['ticker', 'date'], keep='last')
                        
                        existing_dates = pd.read_sql(
                            f"SELECT date::date FROM prices WHERE ticker='{ticker}'", 
                            self.engine
                            )['date'].tolist()
                        
                        new_prices = df[~df['date'].isin(existing_dates)]
                        
                        if not new_prices.empty:
                            new_prices.to_sql('prices', self.engine, if_exists='append', index=False)
                            print(f"{ticker}: +{len(new_prices)} новых дней")
            
            except Exception as e:
                print(f"{ticker}: {e}")
                continue

    def fetch_dividends(self, tickers):
        """Дивиденды"""
        print("Загрузка дивидендов")
        for ticker in tickers[:20]:
            try:
                divs = self._get_json(
                    f"engines/stock/markets/shares/boards/TQBR/securities/{ticker}/dividends"
                )
                if divs['dividends']['data']:
                    df = pd.DataFrame(divs['dividends']['data'], 
                                    columns=divs['dividends']['columns'])
                    df['ticker'] = ticker
                    df.to_sql('dividends', self.engine, if_exists='append', index=False)
                    print(f"{ticker}: {len(df)} дивидендов")
            except:
                pass

    # def fetch_cbr(self):
    #     """Ключевая ставка, инфляция, USD/RUB """
    #     print("Загрузка всех макроданных ЦБ")
        
    #     try:
    #         tables = pd.read_html('https://www.cbr.ru/hd_base/infl/')
    #         df = tables[0].iloc[:20].copy()
            
    #         key_df = pd.DataFrame({
    #             'date': df['Дата'],
    #             'key_rate': df.iloc[:, 1] 
    #         })
    #         key_df = key_df.drop_duplicates(subset=['date'], keep='last')
    #         key_df.to_sql('macro', self.engine, if_exists='append', index=False)
            
    #         infl_df = pd.DataFrame({
    #             'date': df['Дата'],
    #             'inflation_cpi': df.iloc[:, 2]
    #         })
    #         infl_df = infl_df.drop_duplicates(subset=['date'], keep='last')
    #         infl_df.to_sql('macro', self.engine, if_exists='append', index=False)
            
    #         print(f"Ставка и инфляция: {len(key_df)} записей")
            
    #     except Exception as e:
    #         print(f"Таблица ЦБ: {e}")
        
    #     try:
    #         xml = requests.get("https://www.cbr.ru/scripts/XML_daily.asp").content
    #         root = ET.fromstring(xml)
    #         usd_rate = float(next(
    #             (float(v.find('Value').text.replace(',', '.')) 
    #             for v in root.findall('Valute') 
    #             if v.find('CharCode').text == 'USD'), 0
    #         ))
            
    #         usd_df = pd.DataFrame([{
    #             'date': datetime.now().strftime('%Y-%m-%d'),
    #             'USD/RUB': usd_rate
    #         }])
    #         usd_df.to_sql('macro', self.engine, if_exists='append', index=False)  
    #         print(f"USD/RUB: {usd_rate}")
            
    #     except Exception as e:
    #         print(f"USD/RUB: {e}")
    def fetch_cbr(self):
        """Ключевая ставка, инфляция, USD/RUB """
        print("Загрузка макроданных ЦБ")
        
        try:
            tables = pd.read_html('https://www.cbr.ru/hd_base/infl/')
            df = tables[0].iloc[:20].copy()
            
            dates = pd.to_datetime(df['Дата'], format='%m.%Y', errors='coerce').dt.date
        
            key_rates = pd.to_numeric(df.iloc[:, 1].astype(str).str.replace(',', '.'), errors='coerce')
            
            infl_rates = pd.to_numeric(df.iloc[:, 2].astype(str).str.replace(',', '.'), errors='coerce')
            
            valid_mask_key = ~(pd.isna(dates) | pd.isna(key_rates))
            valid_mask_infl = ~(pd.isna(dates) | pd.isna(infl_rates))
            
            key_df = pd.DataFrame({
                'date': dates[valid_mask_key],
                'key_rate': key_rates[valid_mask_key]
            })
            
            infl_df = pd.DataFrame({
                'date': dates[valid_mask_infl],
                'inflation_cpi': infl_rates[valid_mask_infl]
            })
            
            if not key_df.empty:
                key_df.to_sql('macro', self.engine, if_exists='append', index=False)
            if not infl_df.empty:
                infl_df.to_sql('macro', self.engine, if_exists='append', index=False)
                
            print(f"Макроданные: {len(key_df)} ставок, {len(infl_df)} инфляции")
            
        except Exception as e:
            print(f"Таблица ЦБ: {e}")
        
        try:
            xml = requests.get("https://www.cbr.ru/scripts/XML_daily.asp").content
            root = ET.fromstring(xml)
            usd_rate = float(next(
                (float(v.find('Value').text.replace(',', '.')) 
                for v in root.findall('Valute') 
                if v.find('CharCode').text == 'USD'), 0
            ))
            
            # Проверяем, есть ли запись за сегодня
            today = datetime.now().strftime('%Y-%m-%d')
            existing = pd.read_sql(f"SELECT 1 FROM macro WHERE date='{today}' LIMIT 1", self.engine)
            
            if existing.empty:
                usd_df = pd.DataFrame([{
                    'date': today,
                    'USD/RUB ': usd_rate
                }])
                usd_df.to_sql('macro', self.engine, if_exists='append', index=False)
                print(f"USD/RUB: {usd_rate}")
            else:
                print(f"USD/RUB: {usd_rate} (уже есть запись за {today})")
                
        except Exception as e:
            print(f"USD/RUB: {e}")



    def fetch_bond_params(self, tickers):
        """Параметры облигаций"""
        print("Загрузка облигаций")
        for ticker in tickers[:10]:
            try:
                bond = self._get_json(
                    f"engines/stock/markets/bonds/boards/TQOB/securities/{ticker}"
                )
                if bond['securities']['data']:
                    data = dict(zip(bond['securities']['columns'], bond['securities']['data'][0]))
                    data.update({'ticker': ticker, 'updated_at': datetime.now()})
                    pd.DataFrame([data]).to_sql('bonds', self.engine, if_exists='append', index=False)
                    print(f"{ticker}")
            except:
                pass



# ПОД MOEXALGO ДЕЛАЛОСЬ, НО ТЕПЕРЬ БИБЛИОТЕКА НЕСОВМЕСТИМА


# import sys
# import os
# sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

# import requests
# import pandas as pd
# from datetime import datetime, timedelta
# # from sqlalchemy import create_engine
# from database import engine
# import moexalgo as moex 
# from dotenv import load_dotenv
# from xml.etree import ElementTree as ET

# load_dotenv()

# class MOEXFetcher:
#     def __init__(self, db_url):
#         # self.engine = create_engine(db_url)
#         self.engine = engine
#         self.client = moex.MOEXClient()

#     def fetch_instruments(self):

#         """Список акций и облигаций MOEX"""
#         print("Загрузка инструментов")
        
#         # Акции
#         securities = self.client.securities(engine='stock', market='shares', board='TQBR')
#         df = pd.DataFrame(securities['data'], columns=securities['columns'])
#         df = df[['SECID', 'SHORTNAME', 'SECTORNAME', 'CURRENCYID']].rename({
#             'SECID': 'ticker', 
#             'SHORTNAME': 'name', 
#             'SECTORNAME': 'sector',
#             'CURRENCYID': 'currency'
#         }, axis=1)
#         df['type'] = 'stock'
#         df.to_sql('instruments', self.engine, if_exists='replace', index=False)

#         # Облигации
#         bonds = self.client.securities(engine='stock', market='bonds', board='TQOB')
#         bonds_df = pd.DataFrame(bonds['data'], columns=bonds['columns'])
#         bonds_df = bonds_df[['SECID', 'SHORTNAME', 'SECTORNAME', 'CURRENCYID']].rename({
#             'SECID': 'ticker', 
#             'SHORTNAME': 'name', 
#             'SECTORNAME': 'sector',
#             'CURRENCYID': 'currency'
#         }, axis=1)
#         bonds_df['type'] = 'bond'
        
#         # Объединяем
#         instruments_all = pd.concat([df, bonds_df], ignore_index=True)
#         instruments_all.to_sql('instruments', self.engine, if_exists='replace', index=False)
#         print(f"Загружено {len(instruments_all)} инструментов")

#     def fetch_prices(self, tickers, years=5):

#         """Исторические цены за years лет для акций и облигаций"""

#         end_date = datetime.now()
#         start_date = end_date - timedelta(days=years*365)
#         print(f"Загрузка цен для {len(tickers)} тикеров ({years} лет)")
        
#         for ticker in tickers[:50]:  
#             try:
#                 instrument_info = pd.read_sql(
#                     f"SELECT type FROM instruments WHERE ticker='{ticker}' LIMIT 1", 
#                     self.engine
#                 )
                
#                 if instrument_info.empty:
#                     print(f"{ticker}: нет в instruments")
#                     continue
                    
#                 instrument_type = instrument_info['type'].iloc[0]
                
#                 if instrument_type == 'stock':
#                     market = 'shares'
#                     board = 'TQBR'
#                 else:  
#                     market = 'bonds' 
#                     board = 'TQOB'
                
#                 print(f"{ticker} ({instrument_type}): {market}/{board}")
                
#                 candles = self.client.candles(
#                     engine='stock',
#                     market=market,
#                     board=board,
#                     security=ticker,
#                     from_=start_date.strftime('%Y-%m-%d'),
#                     till=end_date.strftime('%Y-%m-%d')
#                 )
                
#                 if candles['data']:
#                     df = pd.DataFrame(candles['data'], columns=candles['columns'])
                    
#                     column_mapping = {
#                         'open': 'open_price',
#                         'close': 'close_price',
#                         'high': 'high_price', 
#                         'low': 'low_price',
#                         'volume': 'volume_shares'
#                     }
                    
#                     df = df.rename({k: v for k, v in column_mapping.items() if k in df.columns}, axis=1)
#                     df['ticker'] = ticker
                    
#                     if 'begin' in df.columns:
#                         df['date'] = pd.to_datetime(df['begin']).dt.date
#                     elif 'trade_date' in df.columns:
#                         df['date'] = pd.to_datetime(df['trade_date']).dt.date
#                     else:
#                         print(f"{ticker}: нет колонки даты")
#                         continue
                    
#                     required_cols = ['ticker', 'date', 'close_price', 'volume']
#                     available_cols = [col for col in required_cols if col in df.columns]
#                     df = df[available_cols]
                    
#                     df.to_sql('prices', self.engine, if_exists='append', index=False)
                    
#                     self.engine.execute(f"""
#                         DELETE FROM prices 
#                         WHERE ticker = '{ticker}' 
#                         AND date < (SELECT MAX(date) FROM prices WHERE ticker = '{ticker}')
#                     """)
                    
#                     print(f"{ticker}: {len(df)} дней")
#                 else:
#                     print(f"{ticker}: нет данных")
                    
#             except Exception as e:
#                 print(f"{ticker}: {e}")
#                 continue
        
#         print("Цены сохранены в таблицу prices")

#     def fetch_dividends(self, tickers):

#         """Дивиденды"""
#         print("Загрузка дивидендов")

#         for ticker in tickers:
#             try:
#                 divs = self.client.dividends(engine='stock', market='shares', security=ticker)
#                 if divs['data']:
#                     df = pd.DataFrame(divs['data'], columns=divs['columns'])
#                     df['ticker'] = ticker
#                     df.to_sql('dividends', self.engine, if_exists='append', index=False)
#                     print(f"{ticker}: {len(df)} дивидендов")
#             except Exception as e:
#                 print(f"{ticker}: {e}")
#                 continue

#     def fetch_cbr_key_rate(self):

#         """Ключевая ставка ЦБ РФ"""
#         print("Загрузка ключевой ставки ЦБ")
        
#         try:
#             tables = pd.read_html('https://www.cbr.ru/hd_base/infl/Infl_stat/')
#             df = tables[0]
#             df = df.iloc[:20]
            
#             df = df.rename(columns={
#                 'Ключевая ставка, % годовых': 'value',
#                 'Дата': 'date'
#             })
            
#             df['value'] = df['value'].astype(str).str.replace(',', '.').astype(float)
#             df['source'] = 'CBR'
#             df['metric'] = 'key_rate'
#             df['updated_at'] = datetime.now()

#             useful_cols = ['date', 'value', 'source', 'metric', 'updated_at']
#             available_cols = [col for col in useful_cols if col in df.columns]
#             key_df = df[available_cols]
            
#             key_df.to_sql('macro', self.engine, if_exists='append', index=False)
#             print(f"Ключевая ставка: {len(key_df)} записей")
#             return key_df
            
#         except Exception as e:
#             print(f"Ошибка ключевой ставки: {e}")
#             return None


#     def fetch_cbr_inflation(self):
        
#         """Инфляция"""
#         print("Загрузка инфляции")
        
#         try:
#             tables = pd.read_html('https://www.cbr.ru/hd_base/infl/Infl_stat/')
#             infl_df = tables[0]  
            
#             infl_df = infl_df.iloc[:20]  
#             infl_df['source'] = 'CBR'
#             infl_df['metric'] = 'inflation_yoy'
#             infl_df['updated_at'] = datetime.now()
            
#             infl_df = infl_df.rename(columns={
#                 'Инфляция, % г/г': 'value',
#                 'Дата': 'date'
#                 })
            
#             useful_cols = ['date', 'value', 'source', 'metric', 'updated_at']
#             available_cols = [col for col in useful_cols if col in infl_df.columns]
#             infl_df = infl_df[available_cols]
            
#             infl_df.to_sql('macro', self.engine, if_exists='append', index=False)
#             print(f"Инфляция: {len(infl_df)} записей")
            
#         except Exception as e:
#             print(f"Ошибка инфляции: {e}")

#     def fetch_cbr(self):

#         """Полный сбор макроданных ЦБ"""

#         self.fetch_cbr_key_rate()
#         self.fetch_cbr_inflation()
        
#         # Курсы валют
#         try:
#             xml_rates = requests.get("https://www.cbr.ru/scripts/XML_daily.asp", timeout=10)
#             root = ET.fromstring(xml_rates.content)
            
#             usd_rate = None
#             for valute in root.findall('Valute'):
#                 if valute.find('CharCode').text == 'USD':
#                     usd_rate = float(valute.find('Value').text.replace(',', '.'))
#                     break
            
#             if usd_rate:
#                 usd_data = pd.DataFrame([{
#                     'date': datetime.now().strftime('%Y-%m-%d'),
#                     'usd_rub': usd_rate,
#                     'metric': 'usd_rub',
#                     'source': 'CBR_daily',
#                     'updated_at': datetime.now()
#                 }])
#                 usd_data.to_sql('macro', self.engine, if_exists='append', index=False)
#                 print(f"USD/RUB: {usd_rate}")
                
#         except Exception as e:
#             print(f"Ошибка курсов валют: {e}")

#     def fetch_bond_params(self, tickers):

#         """Параметры облигаций из MOEX"""
#         print("Загрузка параметров облигаций")

#         for ticker in tickers[:10]:  
#             try:
#                 params = self.client.security(engine='stock', market='bonds', security=ticker)
#                 if params['data']:
#                     bond_data = params['data'][0]
#                     columns = params['columns']
                    
#                     bond_params = {
#                         'ticker': ticker,
#                         'updated_at': datetime.now()
#                     }
                    
#                     field_map = {
#                         'MATDATE': 'maturity_date',
#                         'COUPONVALUE': 'coupon_rate', 
#                         'YIELD': 'yield_to_maturity',
#                         'FACEVALUE': 'face_value',
#                         'ISSUEDATE': 'issue_date',
#                         'LISTNAME': 'list_name'
#                     }
                    
#                     for moex_field, db_field in field_map.items():
#                         if moex_field in columns:
#                             idx = columns.index(moex_field)
#                             bond_params[db_field] = bond_data[idx]
                    
#                     df = pd.DataFrame([bond_params])
#                     df.to_sql('bonds', self.engine, if_exists='append', index=False)
#                     print(f"Есть контакт {ticker}")
                    
#             except Exception as e:
#                 print(f"{ticker}: {e}")
#                 continue


