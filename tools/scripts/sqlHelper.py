import os
import sqlite3
from datetime import datetime

# ---------------------------------------------------
# Paths
# ---------------------------------------------------
SCRIPT_DIR = os.path.dirname(__file__)
ROOT_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
DB_PATH = os.path.join(ROOT_DIR, "data", "system.db")
VOICE_DB_PATH = os.path.join(ROOT_DIR, "data", "voiceText.db")

# ---------------------------------------------------
# DB connection helper
# ---------------------------------------------------
def get_conn():
    os.makedirs(os.path.join(ROOT_DIR, "data"), exist_ok=True)
    return sqlite3.connect(DB_PATH)

# ---------------------------------------------------
# Create syVoiceType table
# ---------------------------------------------------
def init_voice_type_table():
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS syVoiceType (
            svtVoiceType TEXT PRIMARY KEY,
            svtTotalLines INTEGER NOT NULL
        );
    """)

    conn.commit()
    conn.close()

# ---------------------------------------------------
# Insert or update a voice type
# ---------------------------------------------------
def upsert_voice_type(voice_type: str, total_lines: int):
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("""
        INSERT INTO syVoiceType (svtVoiceType, svtTotalLines)
        VALUES (?, ?)
        ON CONFLICT(svtVoiceType) DO UPDATE SET
            svtTotalLines = excluded.svtTotalLines;
    """, (voice_type, total_lines))

    conn.commit()
    conn.close()

# ---------------------------------------------------
# Bulk load voice types from implied list
# ---------------------------------------------------
def load_voice_types(voice_list):
    init_voice_type_table()

    conn = get_conn()
    cur = conn.cursor()

    cur.executemany("""
        INSERT INTO syVoiceType (svtVoiceType, svtTotalLines)
        VALUES (?, ?)
        ON CONFLICT(svtVoiceType) DO UPDATE SET
            svtTotalLines = excluded.svtTotalLines;
    """, voice_list)

    conn.commit()
    conn.close()

# ---------------------------------------------------
# Fetch all voice types
# ---------------------------------------------------
def get_all_voice_types():
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("""
        SELECT svtVoiceType, svtTotalLines
        FROM syVoiceType
        ORDER BY svtTotalLines DESC;
    """)

    rows = cur.fetchall()
    conn.close()
    return rows

# ---------------------------------------------------
# Create syHistory table
# ---------------------------------------------------
def init_history_table():
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS syHistory (
            shsKey INTEGER PRIMARY KEY AUTOINCREMENT,
            shsType TEXT NOT NULL,
            shsValue TEXT NOT NULL,
            shsDate TEXT NOT NULL,
            shsTime TEXT NOT NULL,
            shsAudit TEXT
        );
    """)

    conn.commit()
    conn.close()

# ---------------------------------------------------
# Insert a history entry
# ---------------------------------------------------
def add_history(shsType: str, shsValue: str, shsAudit: str = ""):
    now = datetime.now()
    date_str = now.strftime("%Y-%m-%d")
    time_str = now.strftime("%H:%M:%S")

    conn = get_conn()
    cur = conn.cursor()

    cur.execute("""
        INSERT INTO syHistory (shsType, shsValue, shsDate, shsTime, shsAudit)
        VALUES (?, ?, ?, ?, ?);
    """, (shsType, shsValue, date_str, time_str, shsAudit))

    conn.commit()
    conn.close()

# ---------------------------------------------------
# Fetch history entries
# ---------------------------------------------------
def get_history(limit: int = 100):
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("""
        SELECT shsKey, shsType, shsValue, shsDate, shsTime, shsAudit
        FROM syHistory
        ORDER BY shsKey DESC
        LIMIT ?;
    """, (limit,))

    rows = cur.fetchall()
    conn.close()
    return rows

# ---------------------------------------------------
# Create syTags table
# ---------------------------------------------------
def init_tags_table():
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS syTags (
            stgKey TEXT PRIMARY KEY,
            stgDescription TEXT
        );
    """)

    conn.commit()
    conn.close()

# ---------------------------------------------------
# Insert or update a tag
# ---------------------------------------------------
def upsert_tag(stgKey: str, stgDescription: str):
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("""
        INSERT INTO syTags (stgKey, stgDescription)
        VALUES (?, ?)
        ON CONFLICT(stgKey) DO UPDATE SET
            stgDescription = excluded.stgDescription;
    """, (stgKey, stgDescription))

    conn.commit()
    conn.close()

# ---------------------------------------------------
# Fetch all tags
# ---------------------------------------------------
def get_all_tags():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
                SELECT stgKey 
                FROM syTags 
                where stgKey != 'neverUse'
                ORDER BY stgKey""")
    rows = [r[0] for r in cur.fetchall()]
    conn.close()
    return rows

# ---------------------------------------------------
# Fetch all tags except neverUse
# ---------------------------------------------------
def get_all_tags_no_never():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT stgKey
        FROM syTags
        WHERE stgKey != 'neverUse'
        ORDER BY stgKey
    """)
    rows = [r[0] for r in cur.fetchall()]
    conn.close()
    return rows

# ---------------------------------------------------
# Remove a specific tag from all vdTags in VoiceData
# for a given voice type
# e.g. "^happy^normal^" - "happy" → "^normal^"
# ---------------------------------------------------
def remove_tag_from_voice_type(voice_type: str, tag: str):
    conn = sqlite3.connect(VOICE_DB_PATH)
    cur = conn.cursor()

    # Fetch all rows that contain this tag for this voice type
    cur.execute("""
        SELECT vdKey, vdTags
        FROM VoiceData
        WHERE lower(vdVoiceType) = ?
          AND vdTags LIKE ?
    """, (voice_type.lower(), f"%^{tag}^%"))

    rows = cur.fetchall()

    updated = 0
    for vd_key, vd_tags in rows:
        # Remove the tag by replacing ^tag^ with ^, then clean up double ^^
        new_tags = vd_tags.replace(f"^{tag}^", "^")
        # If result is just "^" it means tags are now empty
        if new_tags == "^":
            new_tags = ""
        cur.execute("UPDATE VoiceData SET vdTags = ? WHERE vdKey = ?", (new_tags, vd_key))
        updated += 1

    conn.commit()
    conn.close()
    return updated
# Returns: list of (vdKey, vdFileName, vdVoiceText, vdTags)
# include_tags: only return rows that have ALL of these tags
# exclude_tags: never return rows that have ANY of these tags
# "neverUse" and "doNotUse" are always excluded regardless
# ---------------------------------------------------
def get_voice_data(voice_type: str, include_tags: list = None, exclude_tags: list = None, min_length: int = 0):
    conn = sqlite3.connect(VOICE_DB_PATH)
    cur = conn.cursor()

    hard_exclude = ["neverUse", "doNotUse"]
    all_exclude = hard_exclude + [t for t in (exclude_tags or []) if t not in hard_exclude]

    params = [voice_type.lower()]
    where = "WHERE lower(vdVoiceType) = ?"

    for tag in all_exclude:
        where += " AND (vdTags NOT LIKE ? OR vdTags IS NULL)"
        params.append(f"%^{tag}^%")

    for tag in (include_tags or []):
        where += " AND vdTags LIKE ?"
        params.append(f"%^{tag}^%")

    if min_length and min_length > 0:
        where += " AND LENGTH(vdVoiceText) >= ?"
        params.append(min_length)

    cur.execute(f"""
        SELECT vdKey, vdFileName, vdVoiceText, vdTags
        FROM VoiceData
        {where}
    """, params)

    rows = cur.fetchall()
    conn.close()
    return rows

# ---------------------------------------------------
# Manual search: LIKE on vdVoiceText + tag filters
# ref_text supports "*" as wildcard (converted to %)
# Returns: list of (vdKey, vdFileName, vdVoiceText, vdTags)
# ---------------------------------------------------
def get_voice_data_manual(voice_type: str, ref_text: str, include_tags: list = None, exclude_tags: list = None, limit: int = 10, min_length: int = 0):
    conn = sqlite3.connect(VOICE_DB_PATH)
    cur = conn.cursor()

    like_pattern = ref_text.replace("*", "%")

    hard_exclude = ["neverUse", "doNotUse"]
    all_exclude = hard_exclude + [t for t in (exclude_tags or []) if t not in hard_exclude]

    params = [voice_type.lower(), f"%{like_pattern}%"]
    where = "WHERE lower(vdVoiceType) = ? AND vdVoiceText LIKE ?"

    for tag in all_exclude:
        where += " AND (vdTags NOT LIKE ? OR vdTags IS NULL)"
        params.append(f"%^{tag}^%")

    for tag in (include_tags or []):
        where += " AND vdTags LIKE ?"
        params.append(f"%^{tag}^%")

    if min_length and min_length > 0:
        where += " AND LENGTH(vdVoiceText) >= ?"
        params.append(min_length)

    params.append(limit)

    cur.execute(f"""
        SELECT vdKey, vdFileName, vdVoiceText, vdTags
        FROM VoiceData
        {where}
        LIMIT ?
    """, params)

    rows = cur.fetchall()
    conn.close()
    return rows
# ---------------------------------------------------
def update_temp_data_tags(st_key: int, tags_list: list):
    if tags_list:
        formatted = "^" + "^".join(tags_list) + "^"
    else:
        formatted = ""

    conn = get_conn()
    cur = conn.cursor()

    # Read current stData, replace the tags (6th piece, index 5)
    cur.execute("SELECT stData FROM syTempData WHERE stKey = ?", (st_key,))
    row = cur.fetchone()
    if not row:
        conn.close()
        return

    parts = row[0].split("~")
    # Ensure at least 6 pieces
    while len(parts) < 6:
        parts.append("")
    parts[5] = formatted
    new_data = "~".join(parts)

    cur.execute("UPDATE syTempData SET stData = ? WHERE stKey = ?", (new_data, st_key))
    conn.commit()
    conn.close()

# ---------------------------------------------------
# Update vdTags for a VoiceData row by vdKey
# tags_list: e.g. ["happy", "normal", "good"]
# Stored as: ^happy^normal^good^
# ---------------------------------------------------
def update_voice_tags(vd_key: int, tags_list: list):
    if tags_list:
        formatted = "^" + "^".join(tags_list) + "^"
    else:
        formatted = ""

    conn = sqlite3.connect(VOICE_DB_PATH)
    cur = conn.cursor()

    cur.execute("""
        UPDATE VoiceData
        SET vdTags = ?
        WHERE vdKey = ?;
    """, (formatted, vd_key))

    conn.commit()
    conn.close()

# ---------------------------------------------------
# Create syTempData table
# ---------------------------------------------------
def init_temp_data_table():
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS syTempData (
            stKey   INTEGER PRIMARY KEY AUTOINCREMENT,
            stType  TEXT NOT NULL,
            stData  TEXT NOT NULL
        );
    """)

    conn.commit()
    conn.close()

# ---------------------------------------------------
# Clear all rows from syTempData
# ---------------------------------------------------
def clear_temp_data():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("DELETE FROM syTempData;")
    conn.commit()
    conn.close()

# ---------------------------------------------------
# Insert a single row into syTempData
# ---------------------------------------------------
def insert_temp_data(stType: str, stData: str):
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("""
        INSERT INTO syTempData (stType, stData)
        VALUES (?, ?);
    """, (stType, stData))

    conn.commit()
    conn.close()

# ---------------------------------------------------
# Fetch all refMatch rows from syTempData
# Returns: list of (stKey, stData)
# ---------------------------------------------------
def get_temp_ref_matches():
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("""
        SELECT stKey, stData
        FROM syTempData
        WHERE stType = 'refMatch'
        ORDER BY stKey ASC;
    """)

    rows = cur.fetchall()
    conn.close()
    return rows

# ---------------------------------------------------
# Clear all genFile rows from syTempData
# ---------------------------------------------------
def clear_temp_gen_files():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("DELETE FROM syTempData WHERE stType = 'genFile';")
    conn.commit()
    conn.close()

# ---------------------------------------------------
# Fetch all genFile rows from syTempData
# Returns: list of (stKey, stData)
# stData format: generated\<voicetype>\<lineName>\<#>\<fileName>^voiceText
# ---------------------------------------------------
def get_temp_gen_files():
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("""
        SELECT stKey, stData
        FROM syTempData
        WHERE stType = 'genFile'
        ORDER BY stKey ASC;
    """)

    rows = cur.fetchall()
    conn.close()
    return rows

# ---------------------------------------------------
# Initialize all tables at once
# ---------------------------------------------------
def init_all():
    init_voice_type_table()
    init_history_table()
    init_tags_table()
    init_temp_data_table()