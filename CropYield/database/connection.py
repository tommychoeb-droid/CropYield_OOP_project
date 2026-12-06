"""Controlled PostgreSQL connection with explicit transactions.

Design points (useful to explain in the presentation):
* One place opens connections; nothing else calls psycopg2.connect().
* search_path is set to the cropyield schema, so SQL can say `farmers`
  instead of `cropyield.farmers`. The legacy `crop_records` table is never touched.
* transaction() commits on success and rolls back on ANY error (atomicity).
* All SQL elsewhere must use %s placeholders - values are never pasted into SQL text.
"""
from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Iterator

import psycopg2
from psycopg2.extras import RealDictCursor

from config.settings import DbSettings
from database.exceptions import translate

log = logging.getLogger("cropyield.db")


class Database:
    def __init__(self, settings: DbSettings):
        self._settings = settings
        self._conn = None

    # ---- connection lifecycle -------------------------------------------------
    def connect(self) -> None:
        s = self._settings
        try:
            self._conn = psycopg2.connect(
                host=s.host, port=s.port, dbname=s.dbname, user=s.user,
                password=s.password or None, connect_timeout=5,
                options=f"-c search_path={s.schema},public",
                application_name="CropYield",
            )
        except psycopg2.Error as exc:
            self._conn = None
            raise translate(exc) from exc
        log.info("Connected to %s on %s:%s as %s", s.dbname, s.host, s.port, s.user)

    def is_alive(self) -> bool:
        if self._conn is None or self._conn.closed:
            return False
        try:
            with self._conn.cursor() as cur:
                cur.execute("SELECT 1")
            self._conn.rollback()
            return True
        except psycopg2.Error:
            return False

    def ensure_connected(self) -> None:
        """Reconnect if the link dropped (server restart, sleep, network)."""
        if not self.is_alive():
            self.close()
            self.connect()

    def close(self) -> None:
        if self._conn is not None:
            try:
                self._conn.close()
            finally:
                self._conn = None

    @property
    def notices(self) -> list:
        """RAISE NOTICE messages (e.g. from sp_record_harvest)."""
        return list(self._conn.notices) if self._conn else []

    def _safe_rollback(self) -> None:
        """Roll back, but never let a dead connection hide the original error."""
        try:
            if self._conn is not None and not self._conn.closed:
                self._conn.rollback()
        except psycopg2.Error:
            log.warning("Rollback failed (connection likely lost); it will be reopened on next use.")
            self.close()

    def clear_notices(self) -> None:
        """Stop the driver notice list growing for the life of the connection."""
        if self._conn is not None:
            del self._conn.notices[:]

    # ---- transactions ---------------------------------------------------------
    @contextmanager
    def transaction(self) -> Iterator:
        """Commit if the block succeeds, roll back if anything raises."""
        self.ensure_connected()
        cur = self._conn.cursor(cursor_factory=RealDictCursor)
        try:
            yield cur
            self._conn.commit()
        except Exception as exc:
            self._safe_rollback()
            raise translate(exc) from exc
        finally:
            cur.close()

    def fetch_all(self, sql, params=None) -> list:
        with self.transaction() as cur:
            cur.execute(sql, params)
            return [dict(r) for r in cur.fetchall()]

    def fetch_one(self, sql, params=None):
        with self.transaction() as cur:
            cur.execute(sql, params)
            row = cur.fetchone()
            return dict(row) if row else None
