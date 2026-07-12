# 🎤 AuraCivic — Voice of the Block

> AI-powered municipal ticket routing platform

## Architecture

```
┌─────────────────┐      ┌─────────────────┐      ┌─────────────────┐
│   FRONTEND      │◄────►│    BACKEND      │◄────►│   DATABASE      │
│  (Single HTML)  │      │  (Python/FastAPI│      │   (Supabase)    │
│                 │      │                 │      │                 │
│  Netlify/GH     │      │  Render.com     │      │  PostgreSQL     │
│  Pages/Static   │      │  (Free tier)    │      │  (Free tier)    │
└─────────────────┘      └─────────────────┘      └─────────────────┘
```

## Quick Start

### 1. Backend (Python/FastAPI)
```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### 2. Frontend (Single HTML file)
```bash
# Just open frontend-web/index.html in your browser
# OR drag it to Netlify for instant hosting
```

## Hosting Guide

### Backend → Render.com (Free)
1. Push code to GitHub
2. Go to https://render.com → New Web Service
3. Connect your GitHub repo
4. Add environment variables (Supabase keys, OpenAI key)
5. Deploy

### Frontend → Netlify (Free)
1. Go to https://netlify.com
2. Drag `frontend-web/index.html` onto the page
3. Done! Live URL instantly.

### Database → Supabase (Free)
1. Go to https://supabase.com → New Project
2. Run `database/schema.sql` in SQL Editor
3. Copy API keys to Render environment variables

## Tech Stack

| Layer | Technology | Why |
|-------|-----------|-----|
| Frontend | Vanilla HTML/CSS/JS | Zero build step, instant deploy |
| Backend | Python + FastAPI | Async, auto-docs, ML-ready |
| AI | Whisper + Llama-3 | Voice + intelligent routing |
| Database | Supabase (PostgreSQL) | Real-time, auth, free tier |
| Maps | Leaflet.js | Free, beautiful dark maps |

## Files

```
backend/          ← Python FastAPI (keep as-is)
frontend-web/     ← NEW: Single HTML file frontend
  └── index.html  ← Entire app in one file!
database/         ← SQL schema for Supabase
docs/             ← API documentation
```
