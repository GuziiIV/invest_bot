from sqlalchemy import create_engine, text
import os
from bot.config import config

postgres_engine = create_engine(config["DB_sys"], isolation_level="AUTOCOMMIT")

try:
    with postgres_engine.connect() as conn:
        conn.execute(text("CREATE DATABASE portfolio"))
        # conn.commit()
    print("БД portfolio создана")
    
except Exception as e:
    if "already exists" in str(e).lower():
        print("ℹБД portfolio уже существует")
    else:
        print(f"Ошибка создания БД: {e}")


portfolio_url = config["DB_URL"]
portfolio_engine = create_engine(portfolio_url)

with open("init.sql", "r", encoding="utf-8") as f:
    sql_script = f.read()

try:
    with portfolio_engine.connect() as conn:
        conn.execute(text(sql_script))
        conn.commit()
    print("Вcе таблицы готовы")
except Exception as e:
    print(f"Ошибка таблиц: {e}")

portfolio_engine.dispose()
postgres_engine.dispose()

