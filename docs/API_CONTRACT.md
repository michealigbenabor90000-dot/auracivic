# AuraCivic API Contract

## Base URL
```
Production:  https://api.auracivic.app
Development: http://localhost:8000
```

## Authentication
All endpoints except `/auth/*` require Bearer token:
```
Authorization: Bearer <jwt_token>
```

---

## Endpoints

### Authentication

#### POST /auth/register
Register a new user account.

**Request Body:**
```json
{
  "email": "citizen@example.com",
  "password": "securePassword123",
  "full_name": "Jane Citizen",
  "phone": "+1-555-0123",
  "role": "citizen",
  "neighborhood": "Downtown"
}
```

**Response (201):**
```json
{
  "id": "uuid",
  "email": "citizen@example.com",
  "full_name": "Jane Citizen",
  "role": "citizen",
  "aura_points": 0,
  "created_at": "2026-07-12T18:53:00Z"
}
```

#### POST /auth/login
Login and receive JWT token.

**Request Body (form-data):**
```
username: citizen@example.com
password: securePassword123
```

**Response (200):**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer",
  "user": { ... }
}
```

---

### Tickets

#### POST /tickets/ingest
**One-Tap Ingestion Engine** — Submit voice/photo reports.

**Request (multipart/form-data):**
```
description: "There is a burst water pipe..."
latitude: 40.7128
longitude: -74.0060
address: "5th Ave & Main St"
neighborhood: "Downtown"
audio_file: [binary .m4a/.wav]
image_file: [binary .jpg/.png]
```

**Response (201):**
```json
{
  "id": "uuid",
  "description": "There is a burst water pipe on 5th Avenue...",
  "category": "utilities",
  "priority": "critical",
  "status": "ingested",
  "location": {
    "latitude": 40.7128,
    "longitude": -74.0060,
    "address": "5th Ave & Main St",
    "neighborhood": "Downtown"
  },
  "aura_score": 0,
  "boost_count": 0,
  "audio_url": "/uploads/audio/audio_abc123.m4a",
  "image_url": "/uploads/images/img_abc123.jpg",
  "original_language": "en",
  "translated_text": null,
  "department_tag": "Water Bureau",
  "asset_id": "UTI-2607121853-0042",
  "created_at": "2026-07-12T18:53:00Z",
  "updated_at": "2026-07-12T18:53:00Z"
}
```

#### GET /tickets/
List tickets with filtering.

**Query Parameters:**
```
?status=ingested&category=utilities&neighborhood=Downtown&limit=50&offset=0
```

**Response (200):**
```json
[
  {
    "id": "uuid",
    "description": "...",
    "category": "utilities",
    "priority": "critical",
    "status": "ingested",
    "location": { ... },
    "aura_score": 45,
    "boost_count": 5,
    ...
  }
]
```

#### GET /tickets/{ticket_id}
Get single ticket details.

#### PATCH /tickets/{ticket_id}
Update ticket (officials only).

**Request Body:**
```json
{
  "status": "dispatched",
  "assigned_department": "Water Bureau",
  "notes": "Crew dispatched, ETA 15 min"
}
```

#### POST /tickets/{ticket_id}/boost
**Boost Aura** — Community upvote a ticket.

**Request Body:**
```json
{
  "user_id": "uuid"
}
```

**Response (200):**
```json
{
  "ticket_id": "uuid",
  "new_aura_score": 55,
  "boost_count": 6,
  "aura_level": "high"
}
```

---

### Aura & Hotspots

#### GET /aura/hotspots
Get nearby aura hotspots for the map.

**Query Parameters:**
```
?lat=40.7128&lng=-74.0060&radius_km=5.0
```

**Response (200):**
```json
[
  {
    "ticket_id": "uuid",
    "latitude": 40.7128,
    "longitude": -74.0060,
    "aura_score": 85,
    "aura_level": "high",
    "category": "utilities",
    "description": "Burst water pipe...",
    "boost_count": 9,
    "age_hours": 18.5,
    "status": "ingested",
    "last_boosted_at": "2026-07-12T17:00:00Z",
    "image_url": "/uploads/images/img_abc.jpg"
  }
]
```

#### GET /aura/metrics
**Government Dispatch Console** — Department performance metrics.

**Response (200):**
```json
[
  {
    "department": "Water Bureau",
    "total_tickets": 156,
    "resolved_tickets": 140,
    "in_progress": 12,
    "avg_resolution_hours": 3.2,
    "completion_percentage": 90.0,
    "active_trucks": 8,
    "pending_dispatches": 4
  }
]
```

#### GET /aura/city-summary
Overall city metrics.

**Response (200):**
```json
{
  "total_tickets": 412,
  "resolved_tickets": 298,
  "active_tickets": 114,
  "avg_resolution_hours": 4.2,
  "resolution_rate": 72.3
}
```

---

### WebSocket

#### WS /ws/live
Real-time connection for live updates.

**Client → Server:**
```
ping
```

**Server → Client (ticket created):**
```json
{
  "type": "ticket_update",
  "ticket_id": "uuid",
  "update_type": "created",
  "data": { ...ticket... },
  "timestamp": 1720809180.123
}
```

**Server → Client (aura boosted):**
```json
{
  "type": "aura_boost",
  "ticket_id": "uuid",
  "new_aura_score": 67,
  "boost_count": 7,
  "timestamp": 1720809180.456
}
```

**Server → Client (metrics update):**
```json
{
  "type": "metrics_update",
  "metrics": {
    "water_bureau": { "completion_percentage": 91.0, ... }
  },
  "timestamp": 1720809180.789
}
```

---

## Error Responses

```json
{
  "detail": "Error message here"
}
```

**Status Codes:**
- `400` — Bad Request
- `401` — Unauthorized
- `404` — Not Found
- `422` — Validation Error
- `500` — Internal Server Error
