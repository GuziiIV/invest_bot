from sqlalchemy import create_engine, text
from sentence_transformers import SentenceTransformer
from qdrant_client import QdrantClient
from typing import List, Dict
import pandas as pd
from bot.entities import GoalProfile
from bot.config import config

DB_URL = config['DB_URL']
engine = create_engine(DB_URL)
qdrant_client = QdrantClient(path="./qdrant_storage" ) # "localhost", port=6333
embedder = SentenceTransformer('BAAI/bge-m3')
COLLECTION_NAME = "financial_context"
FINANCIAL_DOCS = [
    {"id": "markowitz", "content": "Модель Марковица оптимизирует портфель по формуле max(μᵀw - λwᵀΣw). Минимизирует риск при заданной доходности через ковариационную матрицу.", "type": "model"},
    {"id": "sharpe", "content": "Коэффициент Шарпа = (Доходность_портфеля - ключевая_ставка) / волатильность_портфеля. Цель — максимум.", "type": "metrics"},
    {"id": "risk_limits", "content": "Консервативный: ≤30% акций, макс 10% в активе. Умеренный: 40-60% акций. Агрессивный: ≥70% акций.", "type": "risk"},
    {"id": "inflation", "content": "Целевая сумма корректируется: FV_real = FV_nominal × (1 + инфляция)^T. Источник: данные ЦБ РФ.", "type": "macro"},
    {"id": "dividend", "content": "Дивидендная доходность = дивиденды_год / цена_акции. Средняя по рынку MOEX: 6-8%.", "type": "stocks"}
]

def init_rag():
    if not qdrant_client.collection_exists(COLLECTION_NAME):
        qdrant_client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config={"size": 1024, "distance": "Cosine"}
        )
        points = [{"id": str(i), "vector": embedder.encode(doc["content"]).tolist(), "payload": doc} 
          for i, doc in enumerate(FINANCIAL_DOCS)]
        # points = [{"id": doc["id"], "vector": embedder.encode(doc["content"]).tolist(), "payload": doc} 
        #          for doc in FINANCIAL_DOCS]
        qdrant_client.upsert(collection_name=COLLECTION_NAME, points=points)

def get_macro_data():
    """АКТУАЛЬНЫЕ цифры макроэкономики"""
    try:
        macro = pd.read_sql_query("""
            SELECT key_rate, inflation_cpi 
            FROM macro ORDER BY date DESC LIMIT 1
        """, engine).iloc[0]
        return f"МАКРОЭКОНОМИКА: ключевая ставка ЦБ РФ {macro['key_rate']:.1f}%, инфляция CPI {macro['inflation_cpi']:.1f}% (данные ЦБ РФ)"
    except:
        return "МАКРОЭКОНОМИКА: ключевая ставка 17.0%, инфляция 8.5% (ЦБ РФ)"

def get_market_snapshot():
    """АКТУАЛЬНЫЕ данные рынка"""
    try:
        top_stocks = pd.read_sql_query("""
            SELECT p.ticker, i.sector, p.close_price, em.dividend_yield
            FROM prices p 
            JOIN instruments i ON p.ticker = i.ticker
            LEFT JOIN equity_metrics em ON p.ticker = em.ticker
            WHERE p.date = (SELECT MAX(date) FROM prices)
            AND i.type = 'stock'
            ORDER BY p.volume DESC LIMIT 5
        """, engine)
        
        stocks = "; ".join([
            f"{r.ticker}:{r.close_price:.0f}₽(дивиденды {r.dividend_yield:.1f}%)"
            for _, r in top_stocks.iterrows() if pd.notna(r.dividend_yield)
        ])
        return f"РЫНОК: топ-5 акций по оборотам MOEX — {stocks}"
    except:
        return "РЫНОК: SBER:285₽(7.2%), GAZP:156₽(8.5%), YNDX:4200₽(0%)"

def rag_explain():

    macro = get_macro_data()
    market = get_market_snapshot()
    
    try:
        hits = qdrant_client.search(
            collection_name=COLLECTION_NAME,
            query_vector=embedder.encode("портфельная оптимизация").tolist(),
            limit=3
        )
        docs = [hit.payload["content"] for hit in hits]
    except:
        docs = [d["content"] for d in FINANCIAL_DOCS[:3]]
    
    return f"{macro}\n\n{market}\n\n" + "\n\n".join(docs)

init_rag()
