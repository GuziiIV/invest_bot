from sqlalchemy import create_engine, Column, Integer, String, Float, Date, JSON, BigInteger, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.dialects.postgresql import JSONB
import os
from bot.config import config

DATABASE_URL = config['DB_URL']

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# Объекты (дублируют init.sql для ORM)
class User(Base):
    __tablename__ = "users"
    telegram_id = Column(BigInteger, primary_key=True)
    profile = Column(JSONB)
    created_at = Column(Date)

class PortfolioORM(Base):
    __tablename__ = "portfolios"
    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, ForeignKey("users.telegram_id"))
    allocations = Column(JSONB)
    metrics = Column(JSONB)
    created_at = Column(Date)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


__all__ = ['engine', 'SessionLocal', 'Base', 'get_db', 'User', 'PortfolioORM']