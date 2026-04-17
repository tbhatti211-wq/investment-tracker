-- migrations/001_initial_schema.sql
-- ---------------------------------------------------------
-- Initial database schema for Investment Tracker.
-- Creates the two core tables: holdings and user_categories.
-- Both tables are tied to Supabase's built-in auth.users table.
-- Run once via setup_database.py or the Supabase SQL editor.
-- ---------------------------------------------------------

-- Enable the uuid extension (already on in Supabase, but safe to call)
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ---------------------------------------------------------
-- TABLE: holdings
-- Stores each investment a user is tracking.
-- One row = one position (e.g. 10 shares of NVDA).
-- ---------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.holdings (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id     UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    ticker      TEXT NOT NULL,
    shares      NUMERIC NOT NULL,
    cost_basis  NUMERIC NOT NULL,
    asset_type  TEXT NOT NULL CHECK (asset_type IN ('stock', 'crypto', 'ETF')),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Index for fast lookups by user
CREATE INDEX IF NOT EXISTS holdings_user_id_idx ON public.holdings(user_id);

-- ---------------------------------------------------------
-- TABLE: user_categories
-- Stores which interest categories a user has selected.
-- One row = one selected category per user.
-- ---------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.user_categories (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id         UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    category_name   TEXT NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    -- Prevent a user from selecting the same category twice
    UNIQUE (user_id, category_name)
);

-- Index for fast lookups by user
CREATE INDEX IF NOT EXISTS user_categories_user_id_idx ON public.user_categories(user_id);

-- ---------------------------------------------------------
-- ROW LEVEL SECURITY (RLS)
-- Ensures users can only read and write their own data.
-- Critical for a multi-user app — without this, any logged-in
-- user could query another user's holdings via the API.
-- ---------------------------------------------------------

ALTER TABLE public.holdings ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_categories ENABLE ROW LEVEL SECURITY;

-- Holdings policies
CREATE POLICY "Users can view their own holdings"
    ON public.holdings FOR SELECT
    USING (auth.uid() = user_id);

CREATE POLICY "Users can insert their own holdings"
    ON public.holdings FOR INSERT
    WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can update their own holdings"
    ON public.holdings FOR UPDATE
    USING (auth.uid() = user_id);

CREATE POLICY "Users can delete their own holdings"
    ON public.holdings FOR DELETE
    USING (auth.uid() = user_id);

-- User categories policies
CREATE POLICY "Users can view their own categories"
    ON public.user_categories FOR SELECT
    USING (auth.uid() = user_id);

CREATE POLICY "Users can insert their own categories"
    ON public.user_categories FOR INSERT
    WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can delete their own categories"
    ON public.user_categories FOR DELETE
    USING (auth.uid() = user_id);
