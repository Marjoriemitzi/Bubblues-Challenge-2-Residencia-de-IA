-- =============================================================================
-- Bubbles Backend Schema (Idempotente)
-- Complementa data-pipeline/db/schema.sql sem alterar places/regioes/evidencias_*.
-- Aderente aos ADRs 0001, 0002 (LGPD/Hard Filters) e 0003 (Quorum >= 3 e No-Show).
-- =============================================================================

-- 1. Membros e Perfil Base (ADR-0002 / RNF02: apenas dados objetivos, nunca textos livres)
CREATE TABLE IF NOT EXISTS members (
    member_id UUID PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    birthdate DATE,
    region VARCHAR(100) NOT NULL DEFAULT 'Asa Sul',
    max_radius_km DOUBLE PRECISION NOT NULL DEFAULT 5.0 CHECK (max_radius_km > 0),
    interests JSONB NOT NULL DEFAULT '[]'::jsonb,
    sociability VARCHAR(20) NOT NULL DEFAULT 'ambivertido'
        CHECK (sociability IN ('introvertido', 'extrovertido', 'ambivertido')),
    conversation_style VARCHAR(20) NOT NULL DEFAULT 'leves'
        CHECK (conversation_style IN ('profundas', 'leves', 'tanto_faz')),
    frequency VARCHAR(20) NOT NULL DEFAULT 'semanal'
        CHECK (frequency IN ('semanal', 'mensal', 'ocasional')),
    wheelchair_required BOOLEAN NOT NULL DEFAULT FALSE,
    noise_tolerance VARCHAR(20) NOT NULL DEFAULT 'baixo'
        CHECK (noise_tolerance IN ('baixo', 'moderado', 'indiferente')),
    large_text BOOLEAN NOT NULL DEFAULT FALSE,
    commitment_points INTEGER NOT NULL DEFAULT 100 CHECK (commitment_points BETWEEN 0 AND 100),
    no_show_count INTEGER NOT NULL DEFAULT 0 CHECK (no_show_count >= 0),
    account_status VARCHAR(30) NOT NULL DEFAULT 'ativo'
        CHECK (account_status IN ('ativo', 'alerta', 'suspenso_temporario')),
    suspended_until TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_members_email ON members (LOWER(email));
CREATE INDEX IF NOT EXISTS idx_members_account_status ON members (account_status);

-- 2. Tokens de recuperação de senha (fluxo ForgotPassword)
CREATE TABLE IF NOT EXISTS password_reset_tokens (
    token_id UUID PRIMARY KEY,
    member_id UUID NOT NULL REFERENCES members (member_id) ON DELETE CASCADE,
    token_hash TEXT NOT NULL UNIQUE,
    expires_at TIMESTAMPTZ NOT NULL,
    used_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_password_reset_member ON password_reset_tokens (member_id);

-- 3. Tokens de dispositivo para Push Notifications (Expo Push API / Airflow)
CREATE TABLE IF NOT EXISTS device_tokens (
    token_id BIGSERIAL PRIMARY KEY,
    member_id UUID NOT NULL REFERENCES members (member_id) ON DELETE CASCADE,
    expo_push_token TEXT NOT NULL UNIQUE,
    platform VARCHAR(20) NOT NULL DEFAULT 'unknown',
    active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_device_tokens_member ON device_tokens (member_id) WHERE active = TRUE;

-- 4. Slots de Pareamento e Encontros (ADR-0003: 3 a 8 membros, quórum mínimo >= 3)
-- Sem FK para places: curadoria.sql trunca places; o snapshot preserva os dados do Local Verificado.
CREATE TABLE IF NOT EXISTS pairing_slots (
    slot_id UUID PRIMARY KEY,
    place_id TEXT NOT NULL,
    osm_type VARCHAR(20),
    osm_id BIGINT,
    activity TEXT NOT NULL,
    turno VARCHAR(40) NOT NULL DEFAULT 'tarde',
    scheduled_at TIMESTAMPTZ NOT NULL,
    checkin_opens_at TIMESTAMPTZ NOT NULL,
    checkin_closes_at TIMESTAMPTZ NOT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'em_formacao'
        CHECK (status IN ('em_formacao', 'confirmado', 'concluido', 'cancelado', 'cancelado_quorum')),
    min_quorum INTEGER NOT NULL DEFAULT 3 CHECK (min_quorum >= 3),
    max_members INTEGER NOT NULL DEFAULT 8 CHECK (max_members BETWEEN 3 AND 8),
    group_interests JSONB NOT NULL DEFAULT '[]'::jsonb,
    icebreakers JSONB NOT NULL DEFAULT '[]'::jsonb,
    venue_snapshot JSONB NOT NULL DEFAULT '{}'::jsonb,
    -- Controle de idempotência para as tarefas agendadas do Apache Airflow
    reminder_24h_sent BOOLEAN NOT NULL DEFAULT FALSE,
    reminder_2h_sent BOOLEAN NOT NULL DEFAULT FALSE,
    reminder_60m_sent BOOLEAN NOT NULL DEFAULT FALSE,
    quorum_evaluated_at TIMESTAMPTZ,
    presence_audited_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_pairing_slots_place_turno
    ON pairing_slots (place_id, turno, status);
CREATE INDEX IF NOT EXISTS idx_pairing_slots_scheduled
    ON pairing_slots (scheduled_at, status);
CREATE INDEX IF NOT EXISTS idx_pairing_slots_osm
    ON pairing_slots (osm_type, osm_id);

-- 5. Participação de Membros em um Slot de Pareamento / Encontro
CREATE TABLE IF NOT EXISTS slot_members (
    slot_id UUID NOT NULL REFERENCES pairing_slots (slot_id) ON DELETE CASCADE,
    member_id UUID NOT NULL REFERENCES members (member_id) ON DELETE CASCADE,
    participation_status VARCHAR(30) NOT NULL DEFAULT 'alocado'
        CHECK (
            participation_status IN (
                'alocado',
                'confirmado_checkin',
                'desistencia_previa',
                'presente',
                'no_show'
            )
        ),
    checked_in BOOLEAN NOT NULL DEFAULT FALSE,
    checked_in_at TIMESTAMPTZ,
    checkin_latitude DOUBLE PRECISION,
    checkin_longitude DOUBLE PRECISION,
    cancelled_early_at TIMESTAMPTZ,
    joined_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (slot_id, member_id)
);

CREATE INDEX IF NOT EXISTS idx_slot_members_member ON slot_members (member_id);
CREATE INDEX IF NOT EXISTS idx_slot_members_status ON slot_members (slot_id, participation_status);

-- 6. Avaliações Pós-Encontro (RF04 + retroalimentação de places.nota_app)
CREATE TABLE IF NOT EXISTS meeting_feedbacks (
    feedback_id UUID PRIMARY KEY,
    slot_id UUID NOT NULL REFERENCES pairing_slots (slot_id) ON DELETE CASCADE,
    member_id UUID NOT NULL REFERENCES members (member_id) ON DELETE CASCADE,
    place_id TEXT NOT NULL,
    osm_type VARCHAR(20),
    osm_id BIGINT,
    satisfaction SMALLINT NOT NULL CHECK (satisfaction BETWEEN 1 AND 5),
    safety SMALLINT NOT NULL CHECK (safety BETWEEN 1 AND 5),
    attended_count SMALLINT NOT NULL CHECK (attended_count >= 1),
    incident VARCHAR(40),
    comment TEXT,
    meet_again BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (slot_id, member_id)
);

CREATE INDEX IF NOT EXISTS idx_meeting_feedbacks_place ON meeting_feedbacks (place_id);
CREATE INDEX IF NOT EXISTS idx_meeting_feedbacks_osm ON meeting_feedbacks (osm_type, osm_id);

-- 7. Notificações (geradas pela API e pela DAG de agendamento do Apache Airflow)
CREATE TABLE IF NOT EXISTS notifications (
    notification_id UUID PRIMARY KEY,
    member_id UUID NOT NULL REFERENCES members (member_id) ON DELETE CASCADE,
    slot_id UUID REFERENCES pairing_slots (slot_id) ON DELETE SET NULL,
    kind VARCHAR(40) NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    read BOOLEAN NOT NULL DEFAULT FALSE,
    push_sent BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_notifications_member_created
    ON notifications (member_id, created_at DESC);
