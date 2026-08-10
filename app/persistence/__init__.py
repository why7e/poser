"""SQLite persistence for patient and exercise data."""

from .database import (
    DatabaseNotEmptyError,
    DatabaseSchemaError,
    UnsupportedDatabaseError,
    connect,
    initialise_database,
    load_patients,
    save_patients,
)

__all__ = [
    "DatabaseNotEmptyError",
    "DatabaseSchemaError",
    "UnsupportedDatabaseError",
    "connect",
    "initialise_database",
    "load_patients",
    "save_patients",
]
