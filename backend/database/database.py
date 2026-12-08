"""Trusted backend only. Do not import in frontend code."""
import os
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client

load_dotenv(Path(__file__).with_name('.env'))


def get_db():
    url = os.environ.get('SUPABASE_URL')
    key = os.environ.get('SUPABASE_SECRET_KEY')
    if not url or not key or 'YOUR_' in url or 'YOUR_' in key:
        raise RuntimeError('Set SUPABASE_URL and SUPABASE_SECRET_KEY in database/.env')
    return create_client(url, key)
