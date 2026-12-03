-- Create `planner.plan_reference_folder`, one folder of a plan's mood board.
--
-- A folder groups mood board pictures the person wants together, such as
-- "Light" or "Poses". It is a grouping on the Moodboard tab only: Claude reads a
-- reference's folder name and tags along with its caption, but a folder never
-- changes a shot or a plan. `PlanReferenceService` is the only code that
-- writes this table.
--
-- `folder_name` is the label the person sees and can rename.
--
-- `sort_position` is the folder's place on the board, counted from 1.
-- `planner.insert_plan_reference_folder` gives a new folder number 1 and moves the
-- other folders down one, so it lands at the top, and
-- `planner.set_plan_reference_arrangement` renumbers the folders after a drag.
--
-- A reference that is not in any folder has a null
-- `planner.plan_reference.plan_reference_folder_id` and is shown as unsorted. The
-- primary key and the checks are in `R__planner.plan_reference_folder.sql`,
-- together with the foreign key that points at them from
-- `planner.plan_reference`. The foreign key to `planner.plan` is in
-- `R__planner.plan.sql`, next to the key it depends on.

CREATE TABLE IF NOT EXISTS planner.plan_reference_folder (
    plan_reference_folder_id UUID                     NOT NULL DEFAULT gen_random_uuid(),
    plan_id                  UUID                     NOT NULL,
    folder_name              TEXT                     NOT NULL,
    sort_position            INTEGER                  NOT NULL,
    created_at               TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now(),
    updated_at               TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()
);
