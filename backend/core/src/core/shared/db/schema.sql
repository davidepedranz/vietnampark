-- VietnamPark schema. Applied at api startup via Repository.migrate().

CREATE TABLE IF NOT EXISTS users (
    id          BIGSERIAL    PRIMARY KEY,
    username    TEXT         NOT NULL UNIQUE,
    plate       TEXT         UNIQUE
);


CREATE TABLE IF NOT EXISTS sessions (
    token       TEXT         PRIMARY KEY,
    user_id     BIGINT       NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at  TIMESTAMPTZ  NOT NULL,
    expires_at  TIMESTAMPTZ  NOT NULL
);

CREATE INDEX IF NOT EXISTS sessions_user_id_idx ON sessions(user_id);


CREATE TABLE IF NOT EXISTS reservations (
    id          BIGSERIAL    PRIMARY KEY,
    user_id     BIGINT       NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    date        DATE         NOT NULL,
    created_at  TIMESTAMPTZ  NOT NULL,
    expired_at  TIMESTAMPTZ
);

-- One active reservation per user per day.
CREATE UNIQUE INDEX IF NOT EXISTS reservations_user_date_active_uq
    ON reservations(user_id, date)
    WHERE expired_at IS NULL;

CREATE INDEX IF NOT EXISTS reservations_date_idx    ON reservations(date);
CREATE INDEX IF NOT EXISTS reservations_user_id_idx ON reservations(user_id);


CREATE TABLE IF NOT EXISTS gate_entry_attempts (
    id          BIGSERIAL    PRIMARY KEY,
    plate       TEXT,
    decision    TEXT         NOT NULL,
    timestamp   TIMESTAMPTZ  NOT NULL
);


CREATE TABLE IF NOT EXISTS gate_exits (
    id          BIGSERIAL    PRIMARY KEY,
    plate       TEXT         NOT NULL,
    timestamp   TIMESTAMPTZ  NOT NULL
);

-- DELIBERATELY OMITTED: indexes on gate_entry_attempts(plate, timestamp) and
-- gate_exits(plate, timestamp). These are the slow-query teaching surface for
-- /api/me/gate-history and the derived "currently inside" lookup
-- (features.md section 11). Adding them after the audience runs EXPLAIN
-- ANALYZE on stage is the demo. Do not "fix" this without updating the spec.


CREATE TABLE IF NOT EXISTS events (
    id          BIGSERIAL    PRIMARY KEY,
    timestamp   TIMESTAMPTZ  NOT NULL,
    source      TEXT         NOT NULL,
    type        TEXT         NOT NULL,
    payload     JSONB        NOT NULL
);

CREATE INDEX IF NOT EXISTS events_timestamp_idx   ON events(timestamp);
CREATE INDEX IF NOT EXISTS events_source_type_idx ON events(source, type);
