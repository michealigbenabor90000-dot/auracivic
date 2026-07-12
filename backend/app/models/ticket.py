"""Ticket Data Models"""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from enum import Enum

class TicketStatus(str, Enum):
    INGESTED = "ingested"
    CLASSIFIED = "classified"
    ROUTED = "routed"
    DISPATCHED = "dispatched"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CLOSED = "closed"

class TicketPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

class TicketCategory(str, Enum):
    UTILITIES = "utilities"
    PUBLIC_WORKS = "public_works"
    TRANSPORTATION = "transportation"
    SANITATION = "sanitation"
    PARKS = "parks"
    SAFETY = "safety"
    OTHER = "other"

class GeoLocation(BaseModel):
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    address: Optional[str] = None
    neighborhood: Optional[str] = None

class TicketCreate(BaseModel):
    description: str
    category: TicketCategory
    priority: TicketPriority = TicketPriority.MEDIUM
    location: GeoLocation
    audio_url: Optional[str] = None
    image_url: Optional[str] = None
    original_language: Optional[str] = "en"
    translated_text: Optional[str] = None
    department_tag: Optional[str] = None
    asset_id: Optional[str] = None

class TicketUpdate(BaseModel):
    status: Optional[TicketStatus] = None
    priority: Optional[TicketPriority] = None
    assigned_department: Optional[str] = None
    notes: Optional[str] = None
    dispatch_eta: Optional[datetime] = None

class TicketResponse(BaseModel):
    id: str
    description: str
    category: TicketCategory
    priority: TicketPriority
    status: TicketStatus
    location: GeoLocation
    aura_score: int = Field(default=0, ge=0, le=100)
    boost_count: int = Field(default=0, ge=0)
    audio_url: Optional[str] = None
    image_url: Optional[str] = None
    department_tag: Optional[str] = None
    asset_id: Optional[str] = None
    assigned_department: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    resolved_at: Optional[datetime] = None
    resolution_hours: Optional[float] = None

    class Config:
        from_attributes = True

class TicketListResponse(BaseModel):
    tickets: List[TicketResponse]
    total: int
    page: int
    page_size: int
