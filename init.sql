-- Таблицы для инструментов
CREATE TABLE instruments (
    id SERIAL PRIMARY KEY,
    ticker VARCHAR(20) UNIQUE NOT NULL,
    isin VARCHAR(20),
    type VARCHAR(20) CHECK (type IN ('stock', 'bond')),  -- акции/облигации
    sector VARCHAR(50),  -- нефть, IT, банк и т.д.
    board VARCHAR(20),   -- TQBR, TQOB и т.д.
    currency VARCHAR(3) DEFAULT 'RUB',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    name VARCHAR(50)
);

-- Цены
CREATE TABLE prices (
    id SERIAL PRIMARY KEY,
    ticker VARCHAR(20) REFERENCES instruments(ticker),
    date DATE,
    close_price NUMERIC(12,4),
    volume BIGINT,
    UNIQUE(ticker, date)
);

-- Дивиденды
CREATE TABLE dividends (
    id SERIAL PRIMARY KEY,
    ticker VARCHAR(20) REFERENCES instruments(ticker),
    ex_date DATE,
    pay_date DATE,
    amount NUMERIC(12,4),  -- на акцию
    UNIQUE(ticker, ex_date)
);

-- Облигации (доп. параметры)
CREATE TABLE bonds (
    ticker VARCHAR(20) PRIMARY KEY REFERENCES instruments(ticker),
    maturity_date DATE,
    coupon_rate NUMERIC(6,4),   -- купон %
    coupon_frequency INTEGER,   -- 2=полугодовой
    face_value NUMERIC(12,2) DEFAULT 1000,
    ytm NUMERIC(6,4)            -- рассчитывается
);

-- Рассчитанные метрики
CREATE TABLE equity_metrics (
    ticker VARCHAR(20) PRIMARY KEY REFERENCES instruments(ticker),
    avg_return_5y NUMERIC(6,4),    -- годовая доходность %
    volatility_5y NUMERIC(6,4),    -- годовая волатильность %
    dividend_yield NUMERIC(6,4),   -- дивидендная доходность %
    beta NUMERIC(6,4),             -- CAPM beta
    updated_at TIMESTAMP
);

CREATE TABLE bond_metrics (
    ticker VARCHAR(20) PRIMARY KEY REFERENCES instruments(ticker),
    ytm NUMERIC(6,4),
    duration_years NUMERIC(6,2),
    current_yield NUMERIC(6,4),
    updated_at TIMESTAMP
);

-- Макро
CREATE TABLE macro (
    date DATE PRIMARY KEY,
    key_rate NUMERIC(6,2),  -- ЦБ %
    inflation_cpi NUMERIC(6,2),  -- годовая инфляция %
    USD/RUB NUMERIC(10,4)
);

-- Пользователи и портфели
CREATE TABLE users (
    telegram_id BIGINT PRIMARY KEY,
    profile JSONB,  -- {"risk": "moderate", "goal": "..."}
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE portfolios (
    id SERIAL PRIMARY KEY,
    user_id BIGINT REFERENCES users(telegram_id),
    allocations JSONB,  
    metrics JSONB,      
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
