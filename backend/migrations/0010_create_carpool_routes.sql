CREATE TABLE carpool_routes (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    group_id INTEGER NOT NULL
        REFERENCES groups(id) ON DELETE CASCADE,

    created_by INTEGER NOT NULL
        REFERENCES users(id) ON DELETE RESTRICT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX carpool_routes_group_id_idx
    ON carpool_routes(group_id);

CREATE TABLE carpool_route_stops (
    route_id INTEGER NOT NULL
        REFERENCES carpool_routes(id) ON DELETE CASCADE,

    position INTEGER NOT NULL CHECK (position >= 0),

    location_id INTEGER NOT NULL
        REFERENCES locations(id) ON DELETE RESTRICT,

    PRIMARY KEY (route_id, position),

    UNIQUE (route_id, location_id)
);

CREATE TABLE carpool_route_segments (
    route_id INTEGER NOT NULL
        REFERENCES carpool_routes(id) ON DELETE CASCADE,

    from_position INTEGER NOT NULL,

    to_position INTEGER NOT NULL,

    distance_meters INTEGER NOT NULL
        CHECK (distance_meters > 0),

    PRIMARY KEY (route_id, from_position),

    CHECK (to_position = from_position + 1),

    FOREIGN KEY (route_id, from_position)
        REFERENCES carpool_route_stops(route_id, position)
        ON DELETE CASCADE,

    FOREIGN KEY (route_id, to_position)
        REFERENCES carpool_route_stops(route_id, position)
        ON DELETE CASCADE
);