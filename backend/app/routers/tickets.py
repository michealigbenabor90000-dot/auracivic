"""Tickets API Router
Handles ticket CRUD, audio/image ingestion, and AI classification
"""
import uuid
from datetime import datetime, timezone
from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from fastapi.responses import JSONResponse

from app.core.database import supabase
from app.models.ticket import TicketCreate, TicketResponse, TicketUpdate, TicketStatus
from app.services.ai_service import AudioProcessor, TicketRouter, AuraCalculator
from app.services.storage_service import StorageService
from app.services.realtime_service import manager

router = APIRouter(prefix="/tickets", tags=["Tickets"])


@router.post("/ingest", response_model=TicketResponse, status_code=status.HTTP_201_CREATED)
async def ingest_ticket(
    description: str = Form(...),
    latitude: float = Form(...),
    longitude: float = Form(...),
    address: Optional[str] = Form(None),
    neighborhood: Optional[str] = Form(None),
    audio_file: Optional[UploadFile] = File(None),
    image_file: Optional[UploadFile] = File(None),
):
    """
    ## One-Tap Ingestion Engine

    Accepts voice recordings + photos, auto-transcribes with Whisper,
    translates if needed, and auto-routes with Llama-3 AI.
    """
    audio_url = None
    image_url = None
    translated_text = None
    original_language = "en"

    # Process audio with Whisper
    if audio_file:
        audio_data = await audio_file.read()
        audio_url = await StorageService.save_audio(audio_data, audio_file.filename)

        # Transcribe
        temp_path = StorageService.get_file_path(audio_url)
        transcription = await AudioProcessor.transcribe_audio(str(temp_path))
        description = transcription["text"]
        original_language = transcription["language"]

        # Translate if non-English
        if original_language != "en":
            translation = await AudioProcessor.translate_to_english(str(temp_path))
            translated_text = translation["translated_text"]

    # Save image
    if image_file:
        image_data = await image_file.read()
        image_url = await StorageService.save_image(image_data, image_file.filename)

    # AI Classification
    classification = await TicketRouter.classify_ticket(description)

    # Create ticket
    ticket_data = {
        "id": str(uuid.uuid4()),
        "description": description,
        "category": classification["category"],
        "priority": classification["priority"],
        "status": TicketStatus.INGESTED,
        "location": {
            "latitude": latitude,
            "longitude": longitude,
            "address": address,
            "neighborhood": neighborhood
        },
        "aura_score": 0,
        "boost_count": 0,
        "audio_url": audio_url,
        "image_url": image_url,
        "original_language": original_language,
        "translated_text": translated_text,
        "department_tag": classification["department_tag"],
        "asset_id": classification["asset_id"],
        "assigned_department": None,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "resolved_at": None,
        "resolution_hours": None
    }

    # Insert to Supabase
    result = supabase.table("tickets").insert(ticket_data).execute()

    if not result.data:
        raise HTTPException(status_code=500, detail="Failed to create ticket")

    created = result.data[0]

    # Broadcast real-time update
    await manager.broadcast_ticket_update(created["id"], "created", created)

    return TicketResponse(**created)


@router.get("/", response_model=List[TicketResponse])
async def list_tickets(
    status: Optional[str] = None,
    category: Optional[str] = None,
    neighborhood: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
):
    """List tickets with optional filtering"""
    query = supabase.table("tickets").select("*")

    if status:
        query = query.eq("status", status)
    if category:
        query = query.eq("category", category)
    if neighborhood:
        query = query.eq("location->>neighborhood", neighborhood)

    result = query.order("created_at", desc=True).limit(limit).offset(offset).execute()
    return [TicketResponse(**t) for t in result.data] if result.data else []


@router.get("/{ticket_id}", response_model=TicketResponse)
async def get_ticket(ticket_id: str):
    """Get a single ticket by ID"""
    result = supabase.table("tickets").select("*").eq("id", ticket_id).single().execute()
    if not result.data:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return TicketResponse(**result.data)


@router.patch("/{ticket_id}", response_model=TicketResponse)
async def update_ticket(ticket_id: str, update: TicketUpdate):
    """Update ticket status, priority, or assignment"""
    update_data = update.model_dump(exclude_unset=True)
    update_data["updated_at"] = datetime.now(timezone.utc).isoformat()

    result = supabase.table("tickets").update(update_data).eq("id", ticket_id).execute()
    if not result.data:
        raise HTTPException(status_code=404, detail="Ticket not found")

    updated = result.data[0]
    await manager.broadcast_ticket_update(ticket_id, "updated", updated)

    return TicketResponse(**updated)


@router.post("/{ticket_id}/boost")
async def boost_aura(ticket_id: str, user_id: str):
    """
    ## Boost Aura

    Citizens upvote a ticket to signal community urgency.
    Increases aura score and prevents duplicate reports.
    """
    # Check if already boosted
    existing = supabase.table("aura_boosts").select("*").eq("ticket_id", ticket_id).eq("user_id", user_id).execute()
    if existing.data:
        raise HTTPException(status_code=400, detail="Already boosted this ticket")

    # Record boost
    boost_data = {
        "id": str(uuid.uuid4()),
        "ticket_id": ticket_id,
        "user_id": user_id,
        "boosted_at": datetime.now(timezone.utc).isoformat()
    }
    supabase.table("aura_boosts").insert(boost_data).execute()

    # Update ticket
    ticket = supabase.table("tickets").select("*").eq("id", ticket_id).single().execute()
    if not ticket.data:
        raise HTTPException(status_code=404, detail="Ticket not found")

    new_boost_count = ticket.data["boost_count"] + 1
    age_hours = (datetime.now(timezone.utc) - datetime.fromisoformat(ticket.data["created_at"])).total_seconds() / 3600

    new_aura = AuraCalculator.calculate_aura(
        new_boost_count, age_hours, ticket.data["priority"]
    )

    updated = supabase.table("tickets").update({
        "boost_count": new_boost_count,
        "aura_score": new_aura,
        "updated_at": datetime.now(timezone.utc).isoformat()
    }).eq("id", ticket_id).execute()

    # Broadcast
    await manager.broadcast_aura_boost(ticket_id, new_aura, new_boost_count)

    return {
        "ticket_id": ticket_id,
        "new_aura_score": new_aura,
        "boost_count": new_boost_count,
        "aura_level": AuraCalculator.get_aura_level(new_aura)
    }
