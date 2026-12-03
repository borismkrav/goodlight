-- Create the view `planner.plan_participants`.
--
-- One row per `planner.plan_participant` row: the participant's place on one
-- plan, joined to the participant's own row from `planner.participants` so the
-- People tab and the PDF show a name, the notes, and the ways to reach the
-- person without a second request. The participant's columns come first, then
-- the columns of the place on the plan: `plan_participant_id`, `plan_id`,
-- `plan_role`, `added_to_plan_at` (the time the person was added to the plan),
-- and `plan_participant_updated_at` (the time the row last changed, which today
-- is the last change of the role). The participant's own `created_at` and
-- `updated_at` stay under their names, which is why the plan row's times have
-- different ones.
--
-- `photo_updated_at` comes from the participant and is the last column, because
-- `CREATE OR REPLACE VIEW` can only add columns at the end.
--
-- The name starts with `1_` because the view reads a `0_` view, so Flyway runs
-- it after `0_view_participants` and before the stored functions that return
-- its row type.

CREATE OR REPLACE VIEW planner.plan_participants AS
SELECT
    planner.participants.participant_id,
    planner.participants.owner_person_id,
    planner.participants.first_name,
    planner.participants.last_name,
    planner.participants.display_name,
    planner.participants.notes_json,
    planner.participants.notes_text,
    planner.participants.is_archived,
    planner.participants.created_at,
    planner.participants.updated_at,
    planner.participants.contact_channels,
    planner.participants.plan_count,
    planner.plan_participant.plan_participant_id,
    planner.plan_participant.plan_id,
    planner.plan_participant.plan_role,
    planner.plan_participant.created_at AS added_to_plan_at,
    planner.plan_participant.updated_at AS plan_participant_updated_at,
    planner.participants.photo_updated_at
FROM planner.plan_participant
JOIN planner.participants
    ON planner.participants.participant_id = planner.plan_participant.participant_id;
