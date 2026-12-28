-- =====================================================================
-- 01_schema.sql : tables de l'application (exécuté par le compte admin)
-- =====================================================================

-- Types énumérés : la base refuse toute valeur hors liste, même si la
-- validation Python était contournée (défense en profondeur).
CREATE TYPE incident_category AS ENUM ('network', 'hardware', 'software', 'access', 'other');
CREATE TYPE severity_level    AS ENUM ('low', 'medium', 'high', 'critical');
CREATE TYPE incident_status   AS ENUM ('open', 'in_progress', 'resolved', 'closed');

-- ---------------------------------------------------------------------
-- incidents : historique fictif, consulté en LECTURE SEULE par query_db
-- ---------------------------------------------------------------------
CREATE TABLE incidents (
    id          SERIAL PRIMARY KEY,
    title       TEXT              NOT NULL,
    description TEXT              NOT NULL,
    category    incident_category NOT NULL,
    severity    severity_level    NOT NULL,
    status      incident_status   NOT NULL DEFAULT 'open',
    service     TEXT              NOT NULL,
    assignee    TEXT,
    created_at  TIMESTAMPTZ       NOT NULL DEFAULT now(),
    resolved_at TIMESTAMPTZ,
    CONSTRAINT resolved_after_created CHECK (resolved_at IS NULL OR resolved_at >= created_at),
    -- un incident résolu/clos a une date de résolution, et seulement lui
    CONSTRAINT resolved_at_matches_status CHECK (
        (status IN ('resolved', 'closed')) = (resolved_at IS NOT NULL)
    )
);

-- ---------------------------------------------------------------------
-- tickets : seule table où l'application peut écrire (via create_ticket)
-- ---------------------------------------------------------------------
CREATE TABLE tickets (
    id             SERIAL PRIMARY KEY,
    title          TEXT           NOT NULL CHECK (char_length(title) BETWEEN 5 AND 120),
    description    TEXT           NOT NULL CHECK (char_length(description) BETWEEN 10 AND 2000),
    category       incident_category NOT NULL,
    priority       severity_level NOT NULL,
    status         TEXT           NOT NULL DEFAULT 'new' CHECK (status = 'new'),
    -- Traçabilité de la validation humaine (phase 5)
    approved_by    TEXT           NOT NULL,
    -- Identifiant unique du jeton d'approbation : la contrainte UNIQUE garantit
    -- au niveau de la base qu'un même jeton ne peut pas créer deux tickets.
    approval_nonce TEXT           NOT NULL UNIQUE,
    created_at     TIMESTAMPTZ    NOT NULL DEFAULT now()
);
