-- Create `planner.google_places_monthly_usage`, how many billed Google Places calls a person made in one month.
--
-- Google gives 5,000 free Text Search Pro calls a month and charges for every
-- call after that. The app counts each call here before it makes it, and
-- stops using Google for the rest of the month at the limit the application
-- sets, below Google's free allowance. One row per person and month keeps the
-- history and starts every month at zero without a reset job.
--
-- `usage_month` is the first day of the month in Pacific Time, the time zone
-- Google Cloud bills in. `text_search_call_count` is the number of Text
-- Search Pro calls. The free "Test connection" call asks only for place ids,
-- which Google does not bill, so it is not counted. The primary key and the
-- checks are in `R__planner.google_places_monthly_usage.sql`; the foreign key
-- to `planner.person` is in `R__planner.person.sql`.

CREATE TABLE IF NOT EXISTS planner.google_places_monthly_usage (
    person_id              UUID    NOT NULL,
    usage_month            DATE    NOT NULL,
    text_search_call_count INTEGER NOT NULL DEFAULT 0
);
