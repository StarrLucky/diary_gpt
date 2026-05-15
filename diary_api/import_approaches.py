#!/usr/bin/env python3
"""Import approaches.md into diary SQLite database."""

import re
import sqlite3
import sys
from datetime import datetime
from pathlib import Path


DB_PATH = "data/diary.db"

# Patterns to detect entry type from header
_HEADER_RE = re.compile(r"^#{1,4}\s+(.+)$")
_APP_RE = re.compile(r"APP\s*#?\s*(\d+)", re.IGNORECASE)
_DATE_RE = re.compile(r"Date\s*#?\s*(\d+)|^D\s*#?\s*(\d+)", re.IGNORECASE)
_REL_RE = re.compile(r"^R\s*#?\s*(\d+)", re.IGNORECASE)

# Date extraction patterns
_DATE_EXTRACT = re.compile(
    r"(\d{1,2})[./](\d{1,2})[./](20\d{2})"  # DD.MM.YYYY or DD/MM/YYYY
)
_DATE_EXTRACT2 = re.compile(
    r"(20\d{2})[.-](\d{1,2})[.-](\d{1,2})"  # YYYY-MM-DD
)


def _extract_date(text: str) -> datetime:
    """Try to extract a date from text, fallback to 2024-01-01."""
    m = _DATE_EXTRACT.search(text)
    if m:
        day, month, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            return datetime(year, month, day)
        except ValueError:
            pass

    m = _DATE_EXTRACT2.search(text)
    if m:
        year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            return datetime(year, month, day)
        except ValueError:
            pass

    return datetime(2024, 1, 1)


def _detect_tags_from_header(header: str) -> list[str]:
    """Detect entry type from header line."""
    tags = []
    if _APP_RE.search(header):
        tags.append("approach")
    if _DATE_RE.search(header):
        tags.append("date")
    if _REL_RE.search(header):
        tags.append("relationship")
    return tags


def _detect_content_tags(text: str) -> list[str]:
    """Detect additional tags from content."""
    tags = []
    if re.search(r"mistake|should have|lesson", text, re.IGNORECASE):
        tags.append("mistake")
    if re.search(r"\bsex\b|laid|fuck|LMR|escalat", text, re.IGNORECASE):
        tags.append("sex")
    if re.search(r"ghost|flake|didn.t (answer|respond|read)", text, re.IGNORECASE):
        tags.append("ghosted")
    if re.search(r"IOI|interest|signal|indicator", text, re.IGNORECASE):
        tags.append("ioi")
    if re.search(r"kiss|целов", text, re.IGNORECASE):
        tags.append("kiss")
    if re.search(r"boyfriend|BF|husband|married|has a bf", text, re.IGNORECASE):
        tags.append("taken")
    return tags


def parse_file(filepath: str) -> list[dict]:
    """Parse approaches.md into list of entries."""
    text = Path(filepath).read_text(encoding="utf-8")
    lines = text.split("\n")

    entries = []
    current_header = None
    current_lines = []

    for line in lines:
        m = _HEADER_RE.match(line)
        if m and (
            _APP_RE.search(line)
            or _DATE_RE.search(line)
            or _REL_RE.search(line)
            or "No APPROACHES" in line
            or "Speed dating" in line
        ):
            # Save previous entry
            if current_header and current_lines:
                body = "\n".join(current_lines).strip()
                if body:
                    full_text = f"{current_header}\n\n{body}"
                    header_tags = _detect_tags_from_header(current_header)
                    content_tags = _detect_content_tags(full_text)
                    all_tags = list(dict.fromkeys(header_tags + content_tags))  # dedupe
                    if not all_tags:
                        all_tags = ["diary"]
                    entries.append({
                        "header": current_header,
                        "text": full_text,
                        "date": _extract_date(full_text),
                        "tags": ",".join(all_tags),
                    })
            current_header = m.group(1).strip()
            current_lines = []
        else:
            current_lines.append(line)

    # Last entry
    if current_header and current_lines:
        body = "\n".join(current_lines).strip()
        if body:
            full_text = f"{current_header}\n\n{body}"
            header_tags = _detect_tags_from_header(current_header)
            content_tags = _detect_content_tags(full_text)
            all_tags = list(dict.fromkeys(header_tags + content_tags))
            if not all_tags:
                all_tags = ["diary"]
            entries.append({
                "header": current_header,
                "text": full_text,
                "date": _extract_date(full_text),
                "tags": ",".join(all_tags),
            })

    # Also capture non-headed sections (like diary entries between headers)
    return entries


def import_to_db(entries: list[dict], db_path: str):
    """Insert parsed entries into SQLite."""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS diary_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            voice_text TEXT NOT NULL,
            duration INTEGER DEFAULT 0,
            message_id INTEGER DEFAULT 0,
            tags TEXT DEFAULT ''
        )
    """)
    try:
        conn.execute("ALTER TABLE diary_entries ADD COLUMN tags TEXT DEFAULT '';")
    except Exception:
        pass

    for entry in entries:
        conn.execute(
            """INSERT INTO diary_entries (user_id, created_at, voice_text, duration, message_id, tags)
               VALUES (?, ?, ?, 0, 0, ?)""",
            (0, entry["date"].isoformat(), entry["text"], entry["tags"]),
        )

    conn.commit()
    count = conn.execute("SELECT COUNT(*) FROM diary_entries").fetchone()[0]
    conn.close()
    return count


def main():
    filepath = sys.argv[1] if len(sys.argv) > 1 else "../diary/approaches.md"
    db_path = sys.argv[2] if len(sys.argv) > 2 else DB_PATH

    if not Path(filepath).exists():
        print(f"File not found: {filepath}")
        sys.exit(1)

    entries = parse_file(filepath)
    print(f"Parsed {len(entries)} entries:")
    for e in entries:
        print(f"  [{e['tags']:30s}] {e['date'].strftime('%Y-%m-%d')} | {e['header'][:60]}")

    print(f"\nImporting to {db_path}...")
    total = import_to_db(entries, db_path)
    print(f"Done. Total entries in DB: {total}")


if __name__ == "__main__":
    main()
