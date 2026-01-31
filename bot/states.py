from aiogram.dispatcher.filters.state import State, StatesGroup  

class InvestmentGoal(StatesGroup):
    waiting_goal = State()               
    waiting_target_amount = State()    
    waiting_currency = State()
    waiting_term_years = State() 
    waiting_risk_level = State()   
    waiting_initial_amount = State()  
    ready_portfolio = State()          