from typing import List
from pydantic import BaseModel

class StatusCount(BaseModel):
    status: str
    count: int

class LanguageDistribution(BaseModel):
    language: str
    count: int

class TrendPoint(BaseModel):
    date: str
    calls_scheduled: int
    calls_completed: int
    calls_failed: int

class AnalyticsSummaryResponse(BaseModel):
    total_calls_all_time: int
    completion_rate_percent: float
    average_duration_seconds: float
    status_distribution: List[StatusCount]
    language_distribution: List[LanguageDistribution]
    activity_trend: List[TrendPoint]
