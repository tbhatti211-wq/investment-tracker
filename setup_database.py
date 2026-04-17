# setup_database.py
# ---------------------------------------------------------
# One-time script to create all database tables in Supabase.
# Reads migrations/001_initial_schema.sql and executes it
# against the Supabase PostgreSQL database directly.
#
# Requires DATABASE_URL in .env (get from Supabase dashboard:
#   Project Settings → Database → Connection string → URI)
#
# Run with: python3 setup_database.py
# Safe to run multiple times — all statements use IF NOT EXISTS.
# ---------------------------------------------------------

import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    print("ERROR: DATABASE_URL is missing from .env")
    print("Get it from: Supabase Dashboard → Project Settings → Database → Connection string (URI)")
    exit(1)

# Path to the SQL migration file
MIGRATION_FILE = os.path.join(os.path.dirname(__file__), "migrations", "001_initial_schema.sql")

try:
    # Read the SQL file
    with open(MIGRATION_FILE, "r") as f:
        sql = f.read()

    # Connect and execute
    conn = psycopg2.connect(DATABASE_URL)
    conn.autocommit = True
    cursor = conn.cursor()

    print("Running migration: 001_initial_schema.sql ...")
    cursor.execute(sql)

    print("Database setup complete.")
    print("  - Table 'holdings' created (with RLS policies)")
    print("  - Table 'user_categories' created (with RLS policies)")

    cursor.close()
    conn.close()

except psycopg2.Error as e:
    print(f"Database error: {e}")
except FileNotFoundError:
    print(f"Migration file not found: {MIGRATION_FILE}")
except Exception as e:
    print(f"Unexpected error: {e}")
