-- A recorded expense is the shared source for both expense history and
-- the Record Expense feature. Each participant's share is stored separately
-- so equal and custom splits can both be represented exactly in cents.
CREATE TABLE expenses (
    id           SERIAL PRIMARY KEY,
    group_id     INTEGER NOT NULL REFERENCES groups(id) ON DELETE CASCADE,
    description  TEXT NOT NULL,
    amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
    payer_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    created_by   INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX expenses_group_id_created_at_idx
    ON expenses (group_id, created_at DESC, id DESC);

CREATE TABLE expense_splits (
    expense_id   INTEGER NOT NULL REFERENCES expenses(id) ON DELETE CASCADE,
    user_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    share_cents  INTEGER NOT NULL CHECK (share_cents >= 0),
    PRIMARY KEY (expense_id, user_id)
);

CREATE INDEX expense_splits_user_id_idx ON expense_splits (user_id);
