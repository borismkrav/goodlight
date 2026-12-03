"""Backend modules that each stand alone, without a feature folder of their own.

A module that would be the only file in its folder lives here, so the backend
has no folder that holds just `__init__.py` and one module. `session_service`
handles every session message, `db_service` owns the Postgres connection,
`sun_events` computes the day's sun times with Astral, and `open_meteo` calls
the Open-Meteo forecast API.
"""
