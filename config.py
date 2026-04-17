# config.py
# ---------------------------------------------------------
# Central configuration. Loads all environment variables
# from .env and exposes them as a single Config class.
# Every other part of the app imports from here.
# ---------------------------------------------------------

import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # Flask
    SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "change-me-in-production")
    ENV = os.getenv("FLASK_ENV", "development")
    DEBUG = ENV == "development"

    # Supabase
    SUPABASE_URL = os.getenv("SUPABASE_URL")
    SUPABASE_ANON_KEY = os.getenv("SUPABASE_ANON_KEY")
    SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
