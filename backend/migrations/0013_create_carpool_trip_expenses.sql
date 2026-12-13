-- Composite foreign keys enforce that the trip and expense belong to one group.
ALTER TABLE carpool_trips ADD CONSTRAINT carpool_trips_id_group_unique UNIQUE (id, group_id);
ALTER TABLE expenses ADD CONSTRAINT expenses_id_group_unique UNIQUE (id, group_id);

CREATE TABLE carpool_trip_expenses (
    expense_id INTEGER PRIMARY KEY,
    trip_id INTEGER NOT NULL,
    group_id INTEGER NOT NULL,
    FOREIGN KEY (expense_id, group_id) REFERENCES expenses(id, group_id) ON DELETE CASCADE,
    -- Defer this check so group deletion can cascade through both parent tables.
    FOREIGN KEY (trip_id, group_id) REFERENCES carpool_trips(id, group_id)
        DEFERRABLE INITIALLY DEFERRED
);

CREATE INDEX carpool_trip_expenses_trip_idx ON carpool_trip_expenses (trip_id);
