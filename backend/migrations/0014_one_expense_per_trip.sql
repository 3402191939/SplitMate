-- An expense and its trip form one record. Passenger usage remains unique
-- per (trip_id, user_id) through the primary key created in migration 0011.
ALTER TABLE carpool_trip_expenses
    ADD CONSTRAINT carpool_trip_one_expense UNIQUE (trip_id);
