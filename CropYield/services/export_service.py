"""Write a report to CSV or JSON (Stage 8.9).

* CSV is UTF-8 with a byte-order mark so Excel shows names such as "Mariama Bângura" correctly.
* Text that a spreadsheet could run as a formula (starts with = + - @ tab or carriage return) is written with a
  leading apostrophe, so an exported farmer name can never execute in Excel.
* Unknown values are EMPTY in CSV and null in JSON; a real zero is written as 0. A NOT HARVESTED planting therefore
  never looks like a HARVESTED - ZERO PRODUCTION one.
* Files are never overwritten: a name that exists gets _2, _3 ... Each file is written completely to a temporary
  file first, so a failed export never leaves half a file behind.
"""
from __future__ import annotations

import csv
import json
import os
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from config.settings import EXPORT_DIR
from repositories.report_repository import ReportResult

_DANGEROUS_START = ("=", "+", "-", "@", "\t", "\r")


def csv_cell(value) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, (int, float)):
        return repr(value) if isinstance(value, float) else str(value)
    text = str(value)
    return "'" + text if text.startswith(_DANGEROUS_START) else text


def json_value(value):
    if isinstance(value, Decimal):
        as_float = float(value)
        return as_float if Decimal(repr(as_float)) == value or Decimal(str(as_float)) == value else format(value, "f")
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value


def unique_path(directory: Path, stem: str, suffix: str) -> Path:
    """Reserve a file name that does not exist yet (atomic: open with 'x')."""
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    n = 1
    while True:
        name = f"{stem}_{stamp}{'' if n == 1 else f'_{n}'}{suffix}"
        candidate = directory / name
        try:
            with open(candidate, "x"):
                return candidate
        except FileExistsError:
            n += 1


def _write_atomically(path: Path, write_fn, **open_kwargs) -> None:
    tmp = path.with_name(path.name + ".part")
    try:
        with open(tmp, "w", **open_kwargs) as handle:
            write_fn(handle)
        os.replace(tmp, path)
    except Exception:
        for leftover in (tmp, path):
            try:
                if leftover.exists() and (leftover == tmp or leftover.stat().st_size == 0):
                    leftover.unlink()
            except OSError:
                pass
        raise


def export_csv(result: ReportResult, directory: Path | None = None, path: Path | None = None) -> Path:
    target = Path(path) if path else unique_path(Path(directory or EXPORT_DIR), result.key, ".csv")

    def write(handle):
        writer = csv.writer(handle)
        writer.writerow([label for _, label in result.columns])
        for row in result.rows:
            writer.writerow([csv_cell(row.get(key)) for key, _ in result.columns])

    _write_atomically(target, write, encoding="utf-8-sig", newline="")
    return target


def export_json(result: ReportResult, directory: Path | None = None, path: Path | None = None) -> Path:
    target = Path(path) if path else unique_path(Path(directory or EXPORT_DIR), result.key, ".json")
    document = {
        "report": result.title,
        "report_key": result.key,
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "filters": {k: json_value(v) for k, v in result.filters.items()},
        "row_count": len(result.rows),
        "columns": [{"key": k, "label": label} for k, label in result.columns],
        "rows": [{k: json_value(row.get(k)) for k, _ in result.columns} for row in result.rows],
    }
    _write_atomically(target, lambda h: json.dump(document, h, ensure_ascii=False, indent=2), encoding="utf-8")
    return target
