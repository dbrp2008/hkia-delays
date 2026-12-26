-- One row per flight per day.
CREATE TABLE IF NOT EXISTS flights (
    id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    direction      TEXT NOT NULL CHECK (direction IN ('departure', 'arrival')),
    is_cargo       BOOLEAN NOT NULL,
    service_date   DATE NOT NULL,
    scheduled_time TIME NOT NULL,
    flight_no      TEXT NOT NULL,      -- the first number listed
    airline        TEXT NOT NULL,
    places         TEXT[] NOT NULL,    -- destinations or origins
    terminal       TEXT,
    gate           TEXT,
    stand          TEXT,
    status_raw     TEXT NOT NULL,      -- kept exactly as the airport sent it
    actual_at      TIMESTAMP,          -- Hong Kong time
    delay_minutes  INTEGER,            -- negative means early
    cancelled      BOOLEAN NOT NULL,
    UNIQUE (direction, is_cargo, service_date, flight_no, scheduled_time)
);

-- Every number a flight was sold under, so a search by any of them works.
CREATE TABLE IF NOT EXISTS flight_numbers (
    flight_id         BIGINT NOT NULL REFERENCES flights (id) ON DELETE CASCADE,
    number_normalised TEXT NOT NULL,
    PRIMARY KEY (flight_id, number_normalised)
);

CREATE INDEX IF NOT EXISTS flight_numbers_number
    ON flight_numbers (number_normalised);
