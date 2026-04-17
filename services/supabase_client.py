# services/supabase_client.py
# ---------------------------------------------------------
# Single shared Supabase client used across the app.
# Import `supabase` from here — never create a new client
# elsewhere.
#
# Uses the SERVICE ROLE KEY for server-side operations
# (bypasses Row Level Security — use with care).
# ---------------------------------------------------------

import os
from supabase import create_client, Client
from dotenv import load_dotenv

load_dotenv()

url: str = os.getenv("SUPABASE_URL")
key: str = os.getenv("SUPABASE_SERVICE_ROLE_KEY")

supabase: Client = create_client(url, key)
