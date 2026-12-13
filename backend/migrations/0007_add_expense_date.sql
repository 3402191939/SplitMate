-- Keep recording timestamps intact; historical dates use the project timezone.
ALTER TABLE expenses ADD COLUMN expense_date DATE;
UPDATE expenses SET expense_date = (created_at AT TIME ZONE 'Australia/Sydney')::date;
ALTER TABLE expenses ALTER COLUMN expense_date SET NOT NULL;
ALTER TABLE expenses ALTER COLUMN expense_date
    SET DEFAULT ((CURRENT_TIMESTAMP AT TIME ZONE 'Australia/Sydney')::date);
CREATE INDEX expenses_group_id_expense_date_idx
    ON expenses (group_id, expense_date DESC, created_at DESC, id DESC);
