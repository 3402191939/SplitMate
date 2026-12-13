CREATE TABLE locations (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE location_edges (
    location_a_id INTEGER NOT NULL
        REFERENCES locations(id) ON DELETE RESTRICT,

    location_b_id INTEGER NOT NULL
        REFERENCES locations(id) ON DELETE RESTRICT,

    distance_m INTEGER NOT NULL CHECK (distance_m > 0),

    PRIMARY KEY (location_a_id, location_b_id),

    CHECK (location_a_id < location_b_id)
);