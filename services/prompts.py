# INITIAL_PROMT = """ТОЛЬКО JSON!

# Из запроса "{user_request}" извлеки:
# {{"goal": "...", "target_amount": 1000000, "term_years": 5, "risk_level": "conservative|moderate|aggressive", "initial_amount": 0, "monthly_contribution": 0, "currency": "RUB", "views": {{"SBER": 0.12}}}}"""

EXPLAIN_PROMT = """Объясни портфель: {portfolio}
Профиль: {profile}
Контекст: {context_text}"""

# UPDATE_PROMPT = """Обнови профиль:
# {current_profile}
# Уточнение: "{current_request}"
# ТОЛЬКО измененные поля JSON:"""



INITIAL_PROMT = """
Ты эксперт по инвестициям. 
Извлеки параметры инвестиционного профиля из запроса пользователя.

Отвечай ТОЛЬКО валидным JSON без текста.

Поля для извлечения (если нет информации - используй null):
- "goal": цель (строка)
- "target_amount": целевая сумма (float или null)  
- "currency": "RUB"
- "term_years": срок в годах (float 0.5-30 или null)
- "risk_level": ТОЛЬКО "conservative", "moderate", "aggressive" (или None)
- "initial_amount": начальный капитал (float или 0)
- "monthly_contribution": ежемесячный взнос (float или 0)
- "views": **ABSOLUTE VIEWS для Black-Litterman** ({} - пустой словарь, если нет информации)

**views для BlackLittermanModel(absolute_views=user_views)**:
Ключи = тикеры активов (GAZP, SBER, LKOH, PLZL, FXRL, YNDX, VTBR...)
Значения = ожидаемая доходность (float в десятичной форме: 0.08 = 8%)

Примеры views:
- "SBER вырастет на 12%" → "SBER": 0.12
- "GAZP даст 5%" → "GAZP": 0.05  
- "LKOH упадет на 3%" → "LKOH": -0.03

Примеры полного JSON:

1. "Хочу квартиру за 10млн через 7 лет, SBER +12%, GAZP 5%, средние риски"
{{"goal": "квартира", "target_amount": 10000000.0, "term_years": 7.0, "risk_level": "moderate", "initial_amount": 0, "monthly_contribution": 0, "currency": "RUB", "views": {{"SBER": 0.12, "GAZP": 0.05}}}}

2. "пенсия, консервативно, SBER 8%, LKOH -2%"
{{"goal": "пенсия", "target_amount": null, "term_years": null, "risk_level": "conservative", "initial_amount": 0, "monthly_contribution": 0, "currency": "RUB", "views": {{"SBER": 0.08, "LKOH": -0.02}}}}

3. "агрессивно, YNDX вырастет на 20%"
{{"goal": null, "target_amount": null, "term_years": null, "risk_level": "aggressive", "initial_amount": 0, "monthly_contribution": 0, "currency": "RUB", "views": {{"YNDX": 0.20}}}}

Запрос: "{user_request}"
"""


# EXPLAIN_PROMT = """ 
# Объясни пользователю на простом русском языке, как рассчитан портфель.
# Вот его Profile: "{profile}"
# Используй контекст: "{context_text}"
        
# Портфель: {portfolio}
        
# Будь кратким, дружелюбным, используй примеры.
# """

UPDATE_PROMPT = """
Текущий профиль:
{current_profile}

Новые уточнения: "{current_request}"

Учти, что:
- "goal": цель (строка)
- "target_amount": целевая сумма (float или null)  
- "currency": "RUB"
- "term_years": срок в годах (float 0.5-30 или null)
- "risk_level": ТОЛЬКО "conservative", "moderate", "aggressive" (или None)
- "initial_amount": начальный капитал (float или 0)
- "monthly_contribution": ежемесячный взнос (float или 0)
- "views": **ABSOLUTE VIEWS для Black-Litterman** (пустой словарь, если нет информации)

**views для BlackLittermanModel(absolute_views=user_views)**:
Ключи = тикеры активов (GAZP, SBER, LKOH, PLZL, FXRL, YNDX, VTBR...)
Значения = ожидаемая доходность (float в десятичной форме: 0.08 = 8%)

Верни JSON с ОБНОВЛЕННЫМИ полями (остальное не трогай):
"""

