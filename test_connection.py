# test_connection.py
# ---------------------------------------------------------
# One-time script to verify Supabase is reachable.
# Run with: python test_connection.py
# Safe to delete after confirming the connection works.
# ---------------------------------------------------------

import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY")

# Validate that the required variables are present
if not SUPABASE_URL or not SUPABASE_KEY:
    print("ERROR: SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY is missing from .env")
    exit(1)

try:
    from supabase import create_client

    # Attempt to connect
    client = create_client(SUPABASE_URL, SUPABASE_KEY)

    # Try a lightweight query against a table we know doesn't exist yet.
    # If Supabase returns a schema error, the connection itself is live —
    # the table just hasn't been created yet (that's Phase 2).
    try:
        response = client.table("users").select("*").limit(1).execute()
        print("Supabase connected successfully")
    except Exception as query_error:
        error_str = str(query_error)
        if "PGRST205" in error_str or "schema cache" in error_str:
            # Supabase responded — connection is live, table just doesn't exist yet
            print("Supabase connected successfully")
            print("  (Note: 'users' table not created yet — that's Phase 2)")
        else:
            # A real connection error
            raise query_error

    print(f"  URL: {SUPABASE_URL}")

except Exception as e:
    print(f"Connection failed: {e}")
