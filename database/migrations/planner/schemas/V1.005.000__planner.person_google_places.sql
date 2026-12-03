-- Create `planner.person_google_places`, a person's Google Places settings, at most one row per person.
--
-- A person can turn on Google Places for location search and enter their own
-- Google API key. When it is off, or no key is saved, or the month's free
-- calls are used up, the app searches with Nominatim instead.
--
-- The settings live in their own table and not as columns on
-- `planner.person`, because every person stored function returns the whole
-- person row to the browser, and the key must never leave the server.
--
-- `encrypted_api_key` is the key encrypted by the application with the
-- secret in `API_KEY_ENCRYPTION_KEY`, so a copy of the database alone cannot
-- spend money on the person's Google account. `api_key_last_four` is the
-- last four characters, which the settings page shows so the person can tell
-- which key is saved without the key being sent back. The `last_test_`
-- columns hold the result of the last "Test connection": when it ran,
-- whether Google accepted the key, Google's message when it did not, and how
-- long the call took. Saving a new key clears them, because they described
-- the old key.
--
-- The usage access columns let the settings page show Google's own numbers
-- for the month, which an API key cannot read. `encrypted_service_account_json`
-- is the person's Google Cloud service account file, encrypted the same way
-- as the key, because it is a credential for their Google Cloud project.
-- `service_account_email` is the account's email from that file, which the
-- page shows so the person can tell which account is saved.
-- `google_cloud_project_id` is the project that owns the Places key, where
-- Cloud Monitoring counts the Places requests. `billing_export_table` is the
-- BigQuery table that Cloud Billing exports costs to, written as
-- `project.dataset.table`; it may be empty, because a billing export needs
-- billing-admin rights to set up, and the request count works without it.
--
-- The primary key and the checks are in `R__planner.person_google_places.sql`;
-- the foreign key to `planner.person` is in `R__planner.person.sql`.

CREATE TABLE IF NOT EXISTS planner.person_google_places (
    person_id                      UUID                     NOT NULL,
    is_enabled                     BOOLEAN                  NOT NULL DEFAULT FALSE,
    encrypted_api_key              BYTEA                    NULL,
    api_key_last_four              VARCHAR(4)               NULL,
    last_tested_at                 TIMESTAMP WITH TIME ZONE NULL,
    last_test_succeeded            BOOLEAN                  NULL,
    last_test_detail               TEXT                     NULL,
    last_test_latency_ms           INTEGER                  NULL,
    encrypted_service_account_json BYTEA                    NULL,
    service_account_email          VARCHAR(320)             NULL,
    google_cloud_project_id        VARCHAR(30)              NULL,
    billing_export_table           TEXT                     NULL,
    updated_at                     TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()
);
