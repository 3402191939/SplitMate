CREATE TABLE carpool_trips (
    id SERIAL PRIMARY KEY,
    group_id INTEGER NOT NULL REFERENCES groups(id) ON DELETE CASCADE,
    route_id INTEGER NOT NULL REFERENCES carpool_routes(id) ON DELETE RESTRICT,
    trip_date DATE NOT NULL,
    description TEXT NOT NULL CHECK (char_length(description) BETWEEN 1 AND 1000),
    locked BOOLEAN NOT NULL DEFAULT FALSE,
    created_by INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX carpool_trips_group_date_idx
    ON carpool_trips (group_id, trip_date DESC, id DESC);

CREATE TABLE carpool_passenger_usage (
    trip_id INTEGER NOT NULL REFERENCES carpool_trips(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    pickup_location_id INTEGER NOT NULL REFERENCES locations(id) ON DELETE RESTRICT,
    dropoff_location_id INTEGER NOT NULL REFERENCES locations(id) ON DELETE RESTRICT,
    distance_meters INTEGER NOT NULL CHECK (distance_meters > 0),
    PRIMARY KEY (trip_id, user_id),
    CHECK (pickup_location_id <> dropoff_location_id)
);

CREATE INDEX carpool_passenger_usage_user_id_idx
    ON carpool_passenger_usage (user_id);
