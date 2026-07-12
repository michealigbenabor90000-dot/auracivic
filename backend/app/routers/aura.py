"""Aura & Hotspot API Router
Handles map hotspots and neighborhood aura data
"""
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Query

from app.core.database import supabase
from app.models.aura import AuraHotspot, AuraLevel, DepartmentMetrics
from app.services.ai_service import AuraCalculator

router = APIRouter(prefix="/aura", tags=["Aura"])


@router.get("/hotspots", response_model=List[AuraHotspot])
async def get_hotspots(
    lat: float = Query(..., description="Center latitude"),
    lng: float = Query(..., description="Center longitude"),
    radius_km: float = Query(5.0, description="Search radius in km"),
    min_aura: int = Query(0, ge=0, le=100),
):
    """
    ## Get Nearby Aura Hotspots

    Returns glowing issue pins for the map. Unresolved issues glow red
    as aura score increases with community urgency.
    """
    # Approximate degree conversion (1 degree ~ 111km)
    lat_delta = radius_km / 111.0
    lng_delta = radius_km / (111.0 * abs(__import__("math").cos(__import__("math").radians(lat))))

    result = supabase.table("tickets").select("*").eq("status", "ingested").or_(
        f"status.eq.classified,status.eq.routed,status.eq.dispatched,status.eq.in_progress"
    ).gte("location->>latitude", str(lat - lat_delta)).lte("location->>latitude", str(lat + lat_delta)).execute()

    hotspots = []
    for ticket in result.data:
        loc = ticket.get("location", {})
        created = datetime.fromisoformat(ticket["created_at"].replace("Z", "+00:00"))
        age_hours = (datetime.now(timezone.utc) - created).total_seconds() / 3600

        aura_score = ticket.get("aura_score", 0)
        aura_level = AuraCalculator.get_aura_level(aura_score)

        hotspots.append(AuraHotspot(
            ticket_id=ticket["id"],
            latitude=loc.get("latitude", 0),
            longitude=loc.get("longitude", 0),
            aura_score=aura_score,
            aura_level=aura_level,
            category=ticket["category"],
            description=ticket["description"][:100],
            boost_count=ticket.get("boost_count", 0),
            age_hours=age_hours,
            status=ticket["status"],
            last_boosted_at=ticket.get("updated_at"),
            image_url=ticket.get("image_url")
        ))

    # Sort by aura score descending
    hotspots.sort(key=lambda h: h.aura_score, reverse=True)
    return hotspots


@router.get("/metrics", response_model=List[DepartmentMetrics])
async def get_department_metrics():
    """
    ## Government Dispatch Console Metrics

    Returns real-time progress meters for each department.
    """
    departments = ["utilities", "public_works", "transportation", "sanitation", "parks", "safety"]
    metrics = []

    for dept in departments:
        total = supabase.table("tickets").select("id", count="exact").eq("category", dept).execute()
        resolved = supabase.table("tickets").select("id", count="exact").eq("category", dept).eq("status", "resolved").execute()
        in_progress = supabase.table("tickets").select("id", count="exact").eq("category", dept).eq("status", "in_progress").execute()

        total_count = total.count if hasattr(total, 'count') else len(total.data)
        resolved_count = resolved.count if hasattr(resolved, 'count') else len(resolved.data)
        in_progress_count = in_progress.count if hasattr(in_progress, 'count') else len(in_progress.data)

        # Calculate avg resolution time
        resolved_tickets = supabase.table("tickets").select("created_at,resolved_at").eq("category", dept).eq("status", "resolved").execute()

        avg_hours = 0.0
        if resolved_tickets.data:
            total_hours = 0
            for t in resolved_tickets.data:
                created = datetime.fromisoformat(t["created_at"].replace("Z", "+00:00"))
                resolved = datetime.fromisoformat(t["resolved_at"].replace("Z", "+00:00"))
                total_hours += (resolved - created).total_seconds() / 3600
            avg_hours = total_hours / len(resolved_tickets.data)

        completion = (resolved_count / total_count * 100) if total_count > 0 else 0

        metrics.append(DepartmentMetrics(
            department=dept.replace("_", " ").title(),
            total_tickets=total_count,
            resolved_tickets=resolved_count,
            in_progress=in_progress_count,
            avg_resolution_hours=round(avg_hours, 1),
            completion_percentage=round(completion, 1),
            active_trucks=in_progress_count,  # Simplified
            pending_dispatches=total_count - resolved_count - in_progress_count
        ))

    return metrics


@router.get("/city-summary")
async def get_city_summary():
    """Overall city metrics for the dashboard"""
    total = supabase.table("tickets").select("id", count="exact").execute()
    resolved = supabase.table("tickets").select("id", count="exact").eq("status", "resolved").execute()
    active = supabase.table("tickets").select("id", count="exact").neq("status", "resolved").neq("status", "closed").execute()

    # Avg resolution across all departments
    all_resolved = supabase.table("tickets").select("created_at,resolved_at").eq("status", "resolved").execute()
    avg_hours = 0.0
    if all_resolved.data:
        total_h = sum(
            (datetime.fromisoformat(t["resolved_at"].replace("Z", "+00:00")) - 
             datetime.fromisoformat(t["created_at"].replace("Z", "+00:00"))).total_seconds() / 3600
            for t in all_resolved.data
        )
        avg_hours = total_h / len(all_resolved.data)

    return {
        "total_tickets": total.count if hasattr(total, 'count') else len(total.data),
        "resolved_tickets": resolved.count if hasattr(resolved, 'count') else len(resolved.data),
        "active_tickets": active.count if hasattr(active, 'count') else len(active.data),
        "avg_resolution_hours": round(avg_hours, 1),
        "resolution_rate": round((len(resolved.data) / len(total.data) * 100), 1) if total.data else 0
    }
