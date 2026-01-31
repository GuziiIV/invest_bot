# Pydantic схемы

from enum import Enum
from pydantic import BaseModel, Field
from typing import List, Dict, Optional
from datetime import datetime

class RiskLevel(str, Enum):
    conservative = "conservative"
    moderate = "moderate"
    aggressive = "aggressive"

# class GoalProfile(BaseModel):
#     goal: str = Field(..., description="Описание цели")
#     target_amount: float = Field(..., ge=0, description="Целевая сумма")
#     currency: str = "RUB"
#     term_years: float = Field(..., ge=0.5, le=30)
#     risk_level: RiskLevel
#     initial_amount: float = 0
#     monthly_contribution: float = 0
#     views: Optional[Dict[str, float]] = None

class GoalProfile(BaseModel):
    goal: Optional[str] = Field(None, description="Описание цели")
    target_amount: Optional[float] = Field(None, ge=0, description="Целевая сумма")
    currency: str = "RUB"
    term_years: Optional[float] = Field(None, ge=0.5, le=30)
    risk_level: Optional[RiskLevel] = Field(None, description="Уровень риска")
    initial_amount: Optional[float] = Field(None, ge=0)
    monthly_contribution: Optional[float] = Field(None, ge=0)
    views: Optional[Dict[str, float]] = None

    @property
    def risk_display(self) -> str:
        if not self.risk_level:
            return "не указан"
        
        if hasattr(self.risk_level, 'value'): 
            return self.risk_level.value.title()
        return str(self.risk_level).title()   

class PortfolioAsset(BaseModel):
    ticker: str
    weight: float = Field(ge=0, le=1)
    expected_return: float  
    volatility: float       
    sector: str
    type: str 
    dividend_yield: float = 0.0  
    beta: float = 1.0            

class PortfolioSummary(BaseModel):  
    total_return: float        
    total_risk: float          
    sharpe_ratio: float
    max_drawdown: float = 0.0

class Portfolio(BaseModel):  
    allocations: List[PortfolioAsset] = Field(..., min_items=3, max_items=30)
    summary: PortfolioSummary              
    inflation_adjusted_target: float
    model_used: str                        
    risk_level: RiskLevel                  
    created_at: datetime = Field(default_factory=datetime.now)

class ExplainRequest(BaseModel):
    portfolio: Portfolio
    profile: GoalProfile
    user_question: Optional[str] = None
