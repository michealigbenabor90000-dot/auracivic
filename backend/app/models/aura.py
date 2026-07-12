"""Aura System Models"""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from enum import Enum

class AuraLevel(str, Enum):
    LOW = "low"       # 0-33
    MEDIUM = "medium" # 34-66
    HIGH = "high"     # 67-100
    CRITICAL = "critical" # 90+ with age

class AuraBoost(BaseModel):
    ticket_id: str
    user_id: str
    boosted_at: datetime = Field(default_factory=datetime.utcnow)

class AuraHotspot(BaseModel):
    ticket_id: str
    latitude: float
    longitude: float
    aura_score: int = Field(..., ge=0, le=100)
    aura_level: AuraLevel
    category: str
    description: str
    boost_count: int
    age_hours: float
    status: str
    last_boosted_at: Optional[datetime] = None
    image_url: Optional[str] = None

class DepartmentMetrics(BaseModel):
    department: str
    total_tickets: int
    resolved_tickets: int
    in_progress: int
    avg_resolution_hours: float
    completion_percentage: float = Field(..., ge=0, le=100)
    active_trucks: int
    pending_dispatches: int
