"""Supabase Database Client for AuraCivic"""
from supabase import create_client, Client
from app.core.config import get_settings

_settings = get_settings()

supabase: Client = create_client(
    _settings.supabase_url,
    _settings.supabase_key
)

# Admin client for elevated operations
admin_supabase: Client = create_client(
    _settings.supabase_url,
    _settings.supabase_service_role_key
)
