ALTER TABLE groupmembers
    ALTER COLUMN group_id SET NOT NULL,
    ALTER COLUMN user_id SET NOT NULL;

ALTER TABLE groupmembers
    ADD CONSTRAINT groupmembers_group_user_unique UNIQUE (group_id, user_id);