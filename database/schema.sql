-- AuraCivic Supabase Database Schema
-- Run this in your Supabase SQL Editor

-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "postgis";

-- ============================================
-- USERS TABLE
-- ============================================
CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    full_name TEXT NOT NULL,
    phone TEXT,
    role TEXT NOT NULL DEFAULT 'citizen' CHECK (role IN ('citizen', 'official', 'admin')),
    neighborhood TEXT,
    aura_points INTEGER DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Enable RLS on users
ALTER TABLE users ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can read own profile" ON users
    FOR SELECT USING (auth.uid() = id);

CREATE POLICY "Users can update own profile" ON users
    FOR UPDATE USING (auth.uid() = id);

-- ============================================
-- TICKETS TABLE
-- ============================================
CREATE TABLE IF NOT EXISTS tickets (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    description TEXT NOT NULL,
    category TEXT NOT NULL CHECK (category IN ('utilities', 'public_works', 'transportation', 'sanitation', 'parks', 'safety', 'other')),
    priority TEXT NOT NULL DEFAULT 'medium' CHECK (priority IN ('low', 'medium', 'high', 'critical')),
    status TEXT NOT NULL DEFAULT 'ingested' CHECK (status IN ('ingested', 'classified', 'routed', 'dispatched', 'in_progress', 'resolved', 'closed')),

    -- Location (JSONB for flexibility, can add PostGIS later)
    location JSONB NOT NULL DEFAULT '{}',

    -- Aura System
    aura_score INTEGER DEFAULT 0 CHECK (aura_score >= 0 AND aura_score <= 100),
    boost_count INTEGER DEFAULT 0 CHECK (boost_count >= 0),

    -- Media
    audio_url TEXT,
    image_url TEXT,

    -- AI Metadata
    original_language TEXT DEFAULT 'en',
    translated_text TEXT,
    department_tag TEXT,
    asset_id TEXT,

    -- Assignment
    assigned_department TEXT,
    assigned_to UUID REFERENCES users(id),

    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    resolved_at TIMESTAMPTZ,
    resolution_hours FLOAT,

    -- Reporter
    reporter_id UUID REFERENCES users(id)
);

-- Enable RLS on tickets
ALTER TABLE tickets ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Anyone can read tickets" ON tickets
    FOR SELECT USING (true);

CREATE POLICY "Authenticated users can create tickets" ON tickets
    FOR INSERT WITH CHECK (auth.role() = 'authenticated');

CREATE POLICY "Officials can update tickets" ON tickets
    FOR UPDATE USING (
        auth.uid() IN (
            SELECT id FROM users WHERE role IN ('official', 'admin')
        )
    );

-- Index for geo queries
CREATE INDEX idx_tickets_location ON tickets USING GIN (location);
CREATE INDEX idx_tickets_status ON tickets(status);
CREATE INDEX idx_tickets_category ON tickets(category);
CREATE INDEX idx_tickets_created_at ON tickets(created_at DESC);
CREATE INDEX idx_tickets_aura ON tickets(aura_score DESC);

-- ============================================
-- AURA BOOSTS TABLE
-- ============================================
CREATE TABLE IF NOT EXISTS aura_boosts (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    ticket_id UUID NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    boosted_at TIMESTAMPTZ DEFAULT NOW(),

    UNIQUE(ticket_id, user_id) -- One boost per user per ticket
);

ALTER TABLE aura_boosts ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Anyone can read boosts" ON aura_boosts
    FOR SELECT USING (true);

CREATE POLICY "Authenticated users can boost" ON aura_boosts
    FOR INSERT WITH CHECK (auth.role() = 'authenticated');

CREATE INDEX idx_boosts_ticket ON aura_boosts(ticket_id);
CREATE INDEX idx_boosts_user ON aura_boosts(user_id);

-- ============================================
-- TICKET STATUS HISTORY
-- ============================================
CREATE TABLE IF NOT EXISTS ticket_status_history (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    ticket_id UUID NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
    status TEXT NOT NULL,
    changed_by UUID REFERENCES users(id),
    notes TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_status_history_ticket ON ticket_status_history(ticket_id);

-- ============================================
-- DEPARTMENTS TABLE
-- ============================================
CREATE TABLE IF NOT EXISTS departments (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name TEXT NOT NULL UNIQUE,
    code TEXT NOT NULL UNIQUE,
    description TEXT,
    active_trucks INTEGER DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Insert default departments
INSERT INTO departments (name, code, description) VALUES
    ('Water Bureau', 'utilities', 'Water, sewer, and utility infrastructure'),
    ('Public Works', 'public_works', 'Roads, sidewalks, and public infrastructure'),
    ('Transportation', 'transportation', 'Traffic signals, signs, and transit'),
    ('Sanitation', 'sanitation', 'Garbage, recycling, and waste management'),
    ('Parks & Recreation', 'parks', 'Parks, trees, and recreational facilities'),
    ('Public Safety', 'safety', 'Emergency and safety concerns')
ON CONFLICT (code) DO NOTHING;

-- ============================================
-- REALTIME SETUP
-- ============================================
-- Enable realtime for tickets table
ALTER PUBLICATION supabase_realtime ADD TABLE tickets;

-- ============================================
-- FUNCTIONS
-- ============================================

-- Function to update aura_score when boost is added
CREATE OR REPLACE FUNCTION update_ticket_aura()
RETURNS TRIGGER AS $$
DECLARE
    boost_count INT;
    age_hours FLOAT;
    ticket_priority TEXT;
    new_score INT;
BEGIN
    -- Get current boost count
    SELECT COUNT(*) INTO boost_count FROM aura_boosts WHERE ticket_id = NEW.ticket_id;

    -- Get ticket info
    SELECT priority, EXTRACT(EPOCH FROM (NOW() - created_at))/3600
    INTO ticket_priority, age_hours
    FROM tickets WHERE id = NEW.ticket_id;

    -- Calculate aura score
    new_score := LEAST(100, GREATEST(0, 
        boost_count * 10 - 
        CASE WHEN age_hours > 24 THEN (age_hours - 24) * 2 ELSE 0 END +
        CASE ticket_priority
            WHEN 'critical' THEN 20
            WHEN 'high' THEN 10
            WHEN 'medium' THEN 0
            WHEN 'low' THEN -5
            ELSE 0
        END
    ));

    -- Update ticket
    UPDATE tickets 
    SET aura_score = new_score, 
        boost_count = boost_count,
        updated_at = NOW()
    WHERE id = NEW.ticket_id;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Trigger for aura updates
DROP TRIGGER IF EXISTS trigger_update_aura ON aura_boosts;
CREATE TRIGGER trigger_update_aura
    AFTER INSERT ON aura_boosts
    FOR EACH ROW
    EXECUTE FUNCTION update_ticket_aura();

-- Function to calculate resolution time on resolve
CREATE OR REPLACE FUNCTION calculate_resolution_time()
RETURNS TRIGGER AS $$
BEGIN
    IF NEW.status = 'resolved' AND OLD.status != 'resolved' THEN
        NEW.resolved_at := NOW();
        NEW.resolution_hours := EXTRACT(EPOCH FROM (NOW() - OLD.created_at))/3600;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trigger_resolution_time ON tickets;
CREATE TRIGGER trigger_resolution_time
    BEFORE UPDATE ON tickets
    FOR EACH ROW
    EXECUTE FUNCTION calculate_resolution_time();

-- Function to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trigger_tickets_updated_at ON tickets;
CREATE TRIGGER trigger_tickets_updated_at
    BEFORE UPDATE ON tickets
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- VIEWS
-- ============================================

-- Ticket summary view for dashboard
CREATE OR REPLACE VIEW ticket_summary AS
SELECT 
    category,
    COUNT(*) as total_tickets,
    COUNT(*) FILTER (WHERE status = 'resolved') as resolved_tickets,
    COUNT(*) FILTER (WHERE status IN ('dispatched', 'in_progress')) as in_progress,
    COALESCE(AVG(resolution_hours) FILTER (WHERE status = 'resolved'), 0) as avg_resolution_hours,
    ROUND(COUNT(*) FILTER (WHERE status = 'resolved') * 100.0 / NULLIF(COUNT(*), 0), 1) as completion_percentage
FROM tickets
GROUP BY category;

-- Hotspot view for map
CREATE OR REPLACE VIEW aura_hotspots AS
SELECT 
    t.id as ticket_id,
    (t.location->>'latitude')::float as latitude,
    (t.location->>'longitude')::float as longitude,
    t.aura_score,
    CASE 
        WHEN t.aura_score >= 90 THEN 'critical'
        WHEN t.aura_score >= 67 THEN 'high'
        WHEN t.aura_score >= 34 THEN 'medium'
        ELSE 'low'
    END as aura_level,
    t.category,
    t.description,
    t.boost_count,
    EXTRACT(EPOCH FROM (NOW() - t.created_at))/3600 as age_hours,
    t.status,
    t.updated_at as last_boosted_at,
    t.image_url
FROM tickets t
WHERE t.status NOT IN ('resolved', 'closed')
ORDER BY t.aura_score DESC;
