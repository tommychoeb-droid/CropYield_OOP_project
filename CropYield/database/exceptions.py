"""Translate raw psycopg2 errors into messages a user can act on.

PostgreSQL (constraints, triggers, the harvest procedure) stays the final
authority. This module only decides what the user is TOLD. The technical
detail goes to the log, never to the dialog box.
"""
from __future__ import annotations

import logging
import re

import psycopg2

log = logging.getLogger("cropyield.db")


class AppError(Exception):
    """An error whose message is safe to show to the user."""

    def __init__(self, user_message: str, *, retryable: bool = False):
        super().__init__(user_message)
        self.user_message = user_message
        self.retryable = retryable


# constraint name -> friendly sentence (names taken from the live constraint export)
CONSTRAINT_MESSAGES = {
    "uq_production_records_planting": "A harvest has already been recorded for this planting.",
    "uq_crops_crop_name": "A crop with this name already exists.",
    "uq_districts_district_name": "A district with this name already exists.",
    "uq_seasons_name_year": "That season already exists for this year.",
    "uq_crop_varieties_crop_name": "This crop already has a variety with that name.",
    "ck_plots_area_positive_when_known": "Plot area must be greater than zero, or left blank if unknown.",
    "ck_crop_plantings_area_positive": "Planted area must be greater than zero.",
    "ck_production_records_area_positive": "Harvested area must be greater than zero.",
    "ck_production_records_production_nonnegative": "Production cannot be negative (zero is allowed).",
    "ck_production_cycles_end_after_start": "The cycle end date cannot be before the start date.",
    "ck_production_cycles_rainfall_nonnegative": "Rainfall cannot be negative.",
    "ck_farmers_name_not_blank": "The farmer name cannot be blank.",
    "ck_farms_name_not_blank": "The farm name cannot be blank.",
    "ck_plots_name_not_blank": "The plot name cannot be blank.",
    "ck_plots_locality_not_blank": "The locality cannot be only spaces. Leave it empty or type a value.",
    "ck_plots_soil_not_blank": "The soil type cannot be only spaces. Leave it empty or type a value.",
    "ck_crops_name_not_blank": "The crop name cannot be blank.",
    "ck_crop_varieties_name_not_blank": "The variety name cannot be blank.",
    "ck_districts_name_not_blank": "The district name cannot be blank.",
    "ck_seasons_name_not_blank": "The season name cannot be blank.",
    "ck_seasons_year_positive": "The season year must be a positive number.",
    "ck_crop_plantings_expected_yield_positive": "Expected yield must be greater than zero, or left empty if unknown.",
    "ck_crop_plantings_notes_not_blank": "Notes cannot be only spaces. Leave them empty or type text.",
    "ck_production_records_notes_not_blank": "Notes cannot be only spaces. Leave them empty or type text.",
    "ck_crop_plantings_production_system": "Choose a production system from the list.",
    "ck_crop_plantings_water_management": "Choose a water management option from the list.",
}


# ---- foreign-key (23503) wording ------------------------------------------------------------
# PostgreSQL uses the same SQLSTATE for two opposite situations, so the SQLSTATE alone cannot
# choose the message:
#   * INSERT/UPDATE of a child row whose parent is missing -> 'Key (x)=(n) is not present in table "t"'
#   * DELETE/UPDATE of a parent that still has children    -> 'Key (x)=(n) is still referenced from table "t"'
# The detail text is only used to pick a fixed sentence. Key values are never shown to the user.
_MISSING_PARENT = re.compile(r'is not present in table "([^"]+)"')
_STILL_REFERENCED = re.compile(r'is still referenced from table "([^"]+)"')
_SINGULAR = {
    "farmers": "farmer", "farms": "farm", "plots": "plot", "districts": "district",
    "seasons": "season", "crops": "crop", "crop_varieties": "crop variety",
    "production_cycles": "production cycle", "crop_plantings": "crop planting",
    "production_records": "harvest record",
}
_PLURAL = {
    "farmers": "farmers", "farms": "farms", "plots": "plots", "districts": "districts",
    "seasons": "seasons", "crops": "crops", "crop_varieties": "crop varieties",
    "production_cycles": "production cycles", "crop_plantings": "crop plantings",
    "production_records": "harvest records",
}


def _foreign_key_message(diag) -> str:
    detail = getattr(diag, "message_detail", None) or ""
    primary = getattr(diag, "message_primary", None) or ""
    m = _MISSING_PARENT.search(detail)
    if m:
        noun = _SINGULAR.get(m.group(1), m.group(1).replace("_", " "))
        return f"The selected {noun} no longer exists. Refresh the list and choose another."
    m = _STILL_REFERENCED.search(detail)
    if m:
        what = _PLURAL.get(m.group(1), m.group(1).replace("_", " "))
        return f"This record is still linked to {what}, so it cannot be removed. Mark it inactive instead."
    if primary.startswith("update or delete on table"):
        return "This record is linked to other records and cannot be removed. Mark it inactive instead."
    if primary.startswith("insert or update on table"):
        return "A record this one depends on no longer exists. Refresh the list and try again."
    # Unknown wording (for example a server running in another language): stay neutral and never
    # claim "cannot be removed" when we cannot tell that a removal was attempted.
    return "This change conflicts with a related record. Refresh the list and try again."


def translate(error: Exception) -> AppError:
    """Convert any database exception into an AppError (logs the detail)."""
    if isinstance(error, AppError):
        return error
    log.error("Database error: %s", error, exc_info=True)

    if not isinstance(error, psycopg2.Error):
        return AppError("Something unexpected went wrong. Details were saved to the log.")

    code = error.pgcode or ""
    diag = getattr(error, "diag", None)
    constraint = getattr(diag, "constraint_name", None)
    message = getattr(diag, "message_primary", None)

    if code == "23505":    # unique_violation
        return AppError(CONSTRAINT_MESSAGES.get(constraint, "That record already exists."))
    if code == "23503":    # foreign_key_violation: missing parent OR restricted delete (see above)
        # A native FK constraint always carries a constraint name. A validation TRIGGER that raises
        # this code with its own sentence (e.g. a missing production cycle on a new planting) does not;
        # that sentence was written for people, exactly like the trigger messages handled for 23514.
        if not constraint and message and not message.startswith(
                ("insert or update on table", "update or delete on table")):
            return AppError(message)
        return AppError(_foreign_key_message(diag))
    if code == "23514":    # check_violation: CHECK constraints AND the validation triggers
        # Trigger messages are written for people, e.g. 'Harvest date cannot be before planting date.'
        # A named CHECK constraint that is not in the map above must NOT leak PostgreSQL's technical
        # wording ("new row for relation ... violates check constraint ..."). Only trigger-raised
        # errors (no constraint name) carry a sentence that was written for people.
        if constraint:
            return AppError(CONSTRAINT_MESSAGES.get(constraint) or "The values entered break a data rule.")
        return AppError(message or "The values entered break a data rule.")
    if code == "23502":
        return AppError("A required field is missing.")
    if code == "40001":    # lock-order retry raised by fn_validate_production_record
        return AppError("The data changed while saving. Please try again.", retryable=True)
    if code in ("28P01", "28000"):
        return AppError("Database login failed. Check the username and password in your .env file.")
    if code == "3D000":
        return AppError("The database was not found. Check PGDATABASE in your .env file.")
    # Connection-time failures (wrong password, missing database) carry NO SQLSTATE in psycopg2,
    # so they are recognised from the server's message. The fixed sentences below are what the
    # user sees; the raw message (never containing the password) goes to the log only.
    text = str(error).lower()
    if "password authentication failed" in text or "no password supplied" in text \
            or ("role" in text and "does not exist" in text) or "no pg_hba.conf entry" in text:
        return AppError("Database login failed. Check the username and password in your .env file.")
    if "database" in text and "does not exist" in text:
        return AppError("The database was not found. Check PGDATABASE in your .env file.")
    if code == "42501":    # insufficient_privilege: the app login is deliberately limited
        return AppError("The application is not allowed to do that. Ask the administrator if you need it.")
    # Only genuine connection problems mean "cannot reach". Many unrelated server errors are also
    # OperationalError subclasses in psycopg2, but they CARRY a SQLSTATE; a lost connection does not.
    if code.startswith("08") or (not code and isinstance(error, (psycopg2.OperationalError, psycopg2.InterfaceError))):
        return AppError("Cannot reach PostgreSQL. Check that the server is running, then retry.")
    return AppError("The database rejected the request. Details were saved to the log.")
