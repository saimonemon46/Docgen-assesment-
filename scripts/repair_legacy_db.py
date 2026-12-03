"""Safe, idempotent one-time repair script for legacy documents.db data quality issues."""

import argparse
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path


def repair_database(db_path: Path, dry_run: bool = False) -> dict:
    if not db_path.is_file():
        raise FileNotFoundError(f"Database not found: {db_path}")

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute("SELECT * FROM documents ORDER BY id ASC").fetchall()
        swapped = [
            r for r in rows
            if r["applicant_name"].endswith(".docx") and not r["file_path"].endswith(".docx")
        ]
        bad_paths = [
            r for r in rows
            if (r["applicant_name"] if r in swapped else r["file_path"]) == "output/.docx"
        ]
        unrounded = [
            r for r in rows
            if round(r["total_amount"], 2) != r["total_amount"]
        ]

        summary = {
            "swapped_rows": len(swapped),
            "empty_docx_paths": len(bad_paths),
            "unrounded_amounts": len(unrounded),
            "backup_path": None,
        }

        if dry_run or (not swapped and not bad_paths and not unrounded):
            return summary

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = db_path.with_name(f"{db_path.name}.bak.{timestamp}")
        shutil.copy2(db_path, backup_path)
        summary["backup_path"] = str(backup_path)

        with conn:
            for r in swapped:
                conn.execute(
                    "UPDATE documents SET applicant_name = ?, file_path = ? WHERE id = ?",
                    (r["file_path"], r["applicant_name"], r["id"]),
                )
            for r in bad_paths:
                conn.execute(
                    "UPDATE documents SET file_path = ? WHERE id = ?",
                    (f"output/legacy_{r['id']}.docx", r["id"]),
                )
            for r in unrounded:
                conn.execute(
                    "UPDATE documents SET total_amount = ? WHERE id = ?",
                    (round(r["total_amount"], 2), r["id"]),
                )
        return summary
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(description="Repair legacy data quality issues in documents.db")
    parser.add_argument("--db", type=Path, default=Path("documents.db"), help="Path to SQLite database")
    parser.add_argument("--dry-run", action="store_true", help="Inspect issues without modifying the database")
    args = parser.parse_args()

    result = repair_database(args.db, dry_run=args.dry_run)
    mode = "DRY RUN" if args.dry_run else "APPLIED"
    print(f"[{mode}] {args.db}: {result}")


if __name__ == "__main__":
    main()
