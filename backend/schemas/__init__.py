"""Pydantic data models shared across the app.

`models` holds plan, place, location card, tool, and session models;
`gear_models` holds person, gear catalog, and gear session models. No I/O lives
here, so any layer can import these without opening a connection.
"""
