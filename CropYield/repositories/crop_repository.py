"""Crops and their varieties (the reference lists used when planting).

Rules: nothing is deleted - a crop or variety is made inactive and disappears from the pick-lists, while every planting,
harvest and report that already used it stays exactly as it was. Names are unique (a crop's name overall, a variety's
name within its crop) and compared without regard to upper/lower case, so 'maize' cannot sit next to 'Maize'.
"""
from __future__ import annotations

from database.connection import Database
from database.exceptions import AppError
from repositories.registry_repository import clean_text, like_pattern


class CropRepository:
    def __init__(self, db: Database):
        self.db = db

    # ------------------------------------------------------------------ reading
    def list_crops(self, term: str = "", include_inactive: bool = False) -> list:
        pattern = like_pattern(term)
        return self.db.fetch_all(
            """
            SELECT c.crop_id, c.crop_name, c.is_active,
                   COUNT(v.variety_id) AS varieties,
                   COUNT(v.variety_id) FILTER (WHERE v.is_active) AS active_varieties
            FROM crops c
            LEFT JOIN crop_varieties v ON v.crop_id = c.crop_id
            WHERE (%s OR c.is_active)
              AND (c.crop_name ILIKE %s
                   OR EXISTS (SELECT 1 FROM crop_varieties x WHERE x.crop_id = c.crop_id AND x.variety_name ILIKE %s))
            GROUP BY c.crop_id, c.crop_name, c.is_active
            ORDER BY c.crop_name
            """,
            (include_inactive, pattern, pattern))

    def list_varieties(self, crop_id: int, include_inactive: bool = False) -> list:
        return self.db.fetch_all(
            """
            SELECT v.variety_id, v.crop_id, v.variety_name, v.is_active,
                   (SELECT COUNT(*) FROM crop_plantings cp WHERE cp.variety_id = v.variety_id) AS plantings
            FROM crop_varieties v
            WHERE v.crop_id = %s AND (%s OR v.is_active)
            ORDER BY v.variety_name
            """,
            (crop_id, include_inactive))

    # ------------------------------------------------------------------ crops
    def _crop_name_taken(self, cur, name, exclude_id=None):
        cur.execute("SELECT crop_name FROM crops WHERE lower(crop_name) = lower(%s) AND (%s::bigint IS NULL OR crop_id <> %s)",
                    (name, exclude_id, exclude_id))
        return cur.fetchone()

    def create_crop(self, name: str) -> int:
        name = clean_text(name, True, "The crop name")
        with self.db.transaction() as cur:
            hit = self._crop_name_taken(cur, name)
            if hit:
                raise AppError(f"A crop named \"{hit['crop_name']}\" already exists.")
            cur.execute("INSERT INTO crops (crop_name) VALUES (%s) RETURNING crop_id", (name,))
            return cur.fetchone()["crop_id"]

    def rename_crop(self, crop_id: int, name: str) -> None:
        name = clean_text(name, True, "The crop name")
        with self.db.transaction() as cur:
            hit = self._crop_name_taken(cur, name, crop_id)
            if hit:
                raise AppError(f"A crop named \"{hit['crop_name']}\" already exists.")
            cur.execute("UPDATE crops SET crop_name = %s WHERE crop_id = %s", (name, crop_id))

    def set_crop_active(self, crop_id: int, active: bool) -> None:
        """Does not cascade: varieties keep their own status."""
        with self.db.transaction() as cur:
            cur.execute("UPDATE crops SET is_active = %s WHERE crop_id = %s", (active, crop_id))

    # ------------------------------------------------------------------ varieties
    def _variety_name_taken(self, cur, crop_id, name, exclude_id=None):
        cur.execute("""SELECT variety_name FROM crop_varieties
                       WHERE crop_id = %s AND lower(variety_name) = lower(%s) AND (%s::bigint IS NULL OR variety_id <> %s)""",
                    (crop_id, name, exclude_id, exclude_id))
        return cur.fetchone()

    def create_variety(self, crop_id: int, name: str) -> int:
        name = clean_text(name, True, "The variety name")
        with self.db.transaction() as cur:
            hit = self._variety_name_taken(cur, crop_id, name)
            if hit:
                raise AppError(f"This crop already has a variety named \"{hit['variety_name']}\".")
            cur.execute("INSERT INTO crop_varieties (crop_id, variety_name) VALUES (%s, %s) RETURNING variety_id", (crop_id, name))
            return cur.fetchone()["variety_id"]

    def rename_variety(self, variety_id: int, name: str) -> None:
        name = clean_text(name, True, "The variety name")
        with self.db.transaction() as cur:
            cur.execute("SELECT crop_id FROM crop_varieties WHERE variety_id = %s", (variety_id,))
            row = cur.fetchone()
            if row is None:
                raise AppError("That variety no longer exists. Refresh the list.")
            hit = self._variety_name_taken(cur, row["crop_id"], name, variety_id)
            if hit:
                raise AppError(f"This crop already has a variety named \"{hit['variety_name']}\".")
            cur.execute("UPDATE crop_varieties SET variety_name = %s WHERE variety_id = %s", (name, variety_id))

    def set_variety_active(self, variety_id: int, active: bool) -> None:
        """Reactivating needs an ACTIVE parent crop (otherwise it would reappear in pick-lists under a hidden crop)."""
        with self.db.transaction() as cur:
            if active:
                cur.execute("""SELECT c.crop_name, c.is_active AS crop_active FROM crop_varieties v
                               JOIN crops c ON c.crop_id = v.crop_id WHERE v.variety_id = %s FOR SHARE OF c""", (variety_id,))
                parent = cur.fetchone()
                if parent is None:
                    raise AppError("That variety no longer exists. Refresh the list.")
                if not parent["crop_active"]:
                    raise AppError(f"This variety belongs to the inactive crop \"{parent['crop_name']}\". "
                                   "Reactivate the crop first, then the variety.")
            cur.execute("UPDATE crop_varieties SET is_active = %s WHERE variety_id = %s", (active, variety_id))
