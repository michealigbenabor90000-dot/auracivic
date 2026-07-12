"""AI Processing Services for AuraCivic
Handles audio transcription (Whisper), translation, and intelligent routing (Llama-3)
"""
import os
import tempfile
import whisper
import httpx
from typing import Optional, Dict, Any
from datetime import datetime
import logging

from app.core.config import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)

# Lazy-load Whisper model
_whisper_model = None

def get_whisper_model():
    global _whisper_model
    if _whisper_model is None:
        logger.info(f"Loading Whisper model: {settings.whisper_model}")
        _whisper_model = whisper.load_model(settings.whisper_model)
    return _whisper_model


class AudioProcessor:
    """Handles audio ingestion: transcription + translation"""

    @staticmethod
    async def transcribe_audio(audio_path: str) -> Dict[str, Any]:
        """
        Transcribe audio using OpenAI Whisper.
        Returns: {text, language, confidence, segments}
        """
        try:
            model = get_whisper_model()
            result = model.transcribe(audio_path, task="transcribe", fp16=False)

            return {
                "text": result["text"].strip(),
                "language": result.get("language", "unknown"),
                "confidence": result.get("confidence", 0.0),
                "segments": len(result.get("segments", [])),
                "duration": result.get("duration", 0.0)
            }
        except Exception as e:
            logger.error(f"Whisper transcription failed: {e}")
            raise

    @staticmethod
    async def translate_to_english(audio_path: str) -> Dict[str, Any]:
        """Translate non-English audio to English text"""
        try:
            model = get_whisper_model()
            result = model.transcribe(audio_path, task="translate", fp16=False)

            return {
                "translated_text": result["text"].strip(),
                "original_language": result.get("language", "unknown"),
                "duration": result.get("duration", 0.0)
            }
        except Exception as e:
            logger.error(f"Whisper translation failed: {e}")
            raise


class TicketRouter:
    """AI-powered municipal ticket routing using Llama-3"""

    DEPARTMENT_MAP = {
        "utilities": ["water", "sewer", "gas", "electric", "pipe", "leak", "burst", "flood", "hydrant"],
        "public_works": ["pothole", "road", "street", "sidewalk", "graffiti", "trash", "debris"],
        "transportation": ["traffic", "signal", "sign", "parking", "bus", "transit"],
        "sanitation": ["garbage", "recycling", "dumpster", "odor", "sewage"],
        "parks": ["tree", "park", "playground", "grass", "landscaping"],
        "safety": ["crime", "suspicious", "emergency", "fire", "hazard", "dangerous"]
    }

    PRIORITY_KEYWORDS = {
        "critical": ["emergency", "fire", "gas leak", "burst pipe", "injury", "dangerous"],
        "high": ["flood", "broken", "outage", "leak", "hazard"],
        "medium": ["pothole", "graffiti", "trash", "noise"],
        "low": ["suggestion", "improvement", "request"]
    }

    @classmethod
    async def classify_ticket(cls, text: str) -> Dict[str, Any]:
        """
        Classify ticket using keyword matching + Llama-3 fallback.
        Returns: {category, priority, department_tag, asset_id, confidence}
        """
        text_lower = text.lower()

        # Keyword-based classification
        category_scores = {}
        for dept, keywords in cls.DEPARTMENT_MAP.items():
            score = sum(1 for kw in keywords if kw in text_lower)
            if score > 0:
                category_scores[dept] = score

        category = max(category_scores, key=category_scores.get) if category_scores else "other"

        # Priority classification
        priority = "medium"
        for p, keywords in cls.PRIORITY_KEYWORDS.items():
            if any(kw in text_lower for kw in keywords):
                priority = p
                break

        # Generate asset ID
        asset_id = await cls._generate_asset_id(category, text)

        # Try Llama-3 for enhanced classification
        llama_result = await cls._llama_classify(text)

        return {
            "category": llama_result.get("category", category),
            "priority": llama_result.get("priority", priority),
            "department_tag": llama_result.get("department_tag", f"{category}_dept"),
            "asset_id": asset_id,
            "confidence": llama_result.get("confidence", 0.75),
            "ai_summary": llama_result.get("summary", text[:200])
        }

    @classmethod
    async def _generate_asset_id(cls, category: str, text: str) -> str:
        """Generate municipal asset ID"""
        prefix = category[:3].upper()
        timestamp = datetime.utcnow().strftime("%y%m%d%H%M")
        return f"{prefix}-{timestamp}-{hash(text) % 10000:04d}"

    @classmethod
    async def _llama_classify(cls, text: str) -> Dict[str, Any]:
        """Call Llama-3 for intelligent classification"""
        prompt = f"""You are a municipal ticket routing AI. Analyze this citizen report and classify it.

Report: "{text}"

Respond ONLY in this JSON format:
{{
  "category": "utilities|public_works|transportation|sanitation|parks|safety|other",
  "priority": "critical|high|medium|low",
  "department_tag": "specific_department_name",
  "summary": "one_sentence_summary",
  "confidence": 0.0-1.0
}}
"""
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    settings.llama_api_url,
                    json={
                        "model": "llama3",
                        "prompt": prompt,
                        "stream": False,
                        "format": "json"
                    }
                )
                if response.status_code == 200:
                    result = response.json()
                    import json
                    return json.loads(result.get("response", "{}"))
        except Exception as e:
            logger.warning(f"Llama-3 classification failed, using fallback: {e}")

        return {}


class AuraCalculator:
    """Calculate Aura scores based on community engagement and ticket age"""

    @staticmethod
    def calculate_aura(boost_count: int, age_hours: float, priority: str) -> int:
        """
        Aura Score Algorithm:
        - Base: boost_count * 10
        - Age decay: -2 per hour after 24h
        - Priority bonus: critical=+20, high=+10
        - Max: 100, Min: 0
        """
        base = boost_count * 10

        # Age decay after 24 hours
        decay = max(0, (age_hours - 24) * 2) if age_hours > 24 else 0

        # Priority bonus
        priority_bonus = {"critical": 20, "high": 10, "medium": 0, "low": -5}.get(priority, 0)

        score = base - decay + priority_bonus
        return max(0, min(100, int(score)))

    @staticmethod
    def get_aura_level(score: int) -> str:
        if score >= 90:
            return "critical"
        elif score >= 67:
            return "high"
        elif score >= 34:
            return "medium"
        else:
            return "low"
