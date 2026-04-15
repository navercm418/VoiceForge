import os
import sys
import csv
import re
from rapidfuzz import fuzz
from sentence_transformers import SentenceTransformer, util

# ---------------------------------------
# RELATIVE DATABASE PATH (kept for __main__ standalone use)
# ---------------------------------------
SCRIPT_DIR = os.path.dirname(__file__)
DB_PATH = os.path.join(SCRIPT_DIR, "..", "..", "data", "voiceText.db")

# Load semantic model once
_semantic_model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")

# ---------------------------------------
# Punctuation normalization
# ---------------------------------------
def normalize_punct(t: str) -> str:
    t = t.replace("…", "...")
    t = re.sub(r"\.{3,}", "...", t)
    return t.strip()

# ---------------------------------------
# MAIN MATCHER FUNCTION
# voice_rows: list of (vdKey, vdFileName, vdVoiceText) from sqlHelper.get_voice_data()
# Returns:    list of (vdKey, vdFileName, vdVoiceText) — top_k best matches
# ---------------------------------------
def get_best_matches(input_text: str, voice_rows: list, top_k: int = 3):
    if top_k < 2:
        top_k = 2

    semantic_count = top_k - 1  # N-1 semantic matches

    input_text = normalize_punct(input_text)

    if not voice_rows:
        return []

    db_keys  = [r[0] for r in voice_rows]
    db_files = [r[1] for r in voice_rows]
    db_texts = [normalize_punct(r[2]) for r in voice_rows]

    # ---------------------------------------
    # 1) SEMANTIC MATCHING (top_k - 1)
    # ---------------------------------------
    semantic_matches = []
    try:
        input_emb = _semantic_model.encode(input_text, convert_to_tensor=True)
        db_embs = _semantic_model.encode(db_texts, convert_to_tensor=True)

        scores = util.cos_sim(input_emb, db_embs)[0]
        top_results = scores.topk(semantic_count)

        for score, idx in zip(top_results.values, top_results.indices):
            i = int(idx)
            semantic_matches.append((db_keys[i], db_files[i], db_texts[i]))

    except Exception:
        pass

    # ---------------------------------------
    # 2) REGEX / PUNCT / LENGTH MATCH (1)
    # ---------------------------------------
    punct_query = input_text
    input_len = len(punct_query)

    regex_scores = []
    for k, f, t in zip(db_keys, db_files, db_texts):
        score = 0

        if punct_query.endswith("?") and t.endswith("?"):
            score += 50
        if punct_query.endswith("!") and t.endswith("!"):
            score += 50
        if "..." in punct_query and "..." in t:
            score += 50

        score += fuzz.partial_ratio(punct_query, t)

        len_diff = abs(len(t) - input_len)
        score += max(0, 40 - len_diff)

        regex_scores.append((score, k, f, t))

    regex_scores.sort(reverse=True, key=lambda x: x[0])
    _, best_key, best_file, best_text = regex_scores[0]
    regex_match = (best_key, best_file, best_text)

    # ---------------------------------------
    # 3) MERGE + DEDUP
    # ---------------------------------------
    combined = semantic_matches + [regex_match]

    seen = set()
    final = []
    for k, f, t in combined:
        if f not in seen:
            final.append((k, f, t))
            seen.add(f)

    # ---------------------------------------
    # 4) LENGTH FALLBACK
    # ---------------------------------------
    if len(final) < top_k:
        for k, f, t in zip(db_keys, db_files, db_texts):
            if len(t) >= 10 and f not in seen:
                final.append((k, f, t))
                seen.add(f)
            if len(final) == top_k:
                break

    # ---------------------------------------
    # 5) ABSOLUTE GUARANTEE
    # ---------------------------------------
    if len(final) < top_k:
        for k, f, t in zip(db_keys, db_files, db_texts):
            if f not in seen:
                final.append((k, f, t))
                seen.add(f)
            if len(final) == top_k:
                break

    return final[:top_k]

# ---------------------------------------
# MAIN SCRIPT: read textLines.txt
# (standalone use — imports sqlite3 locally)
# ---------------------------------------
if __name__ == "__main__":
    import sqlite3

    if len(sys.argv) < 3:
        print("Usage: python textMatcher.py <voiceType> <matchCount>")
        sys.exit(1)

    voice_type = sys.argv[1].lower()
    top_k = int(sys.argv[2])

    TEXT_LINES_PATH = os.path.join(SCRIPT_DIR, "textLines.txt")

    if not os.path.isfile(TEXT_LINES_PATH):
        print(f"Missing textLines.txt at: {TEXT_LINES_PATH}")
        exit(1)

    # Load voice rows directly for standalone use
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        SELECT vdKey, vdFileName, vdVoiceText
        FROM VoiceData
        WHERE lower(vdVoiceType) = ?
    """, (voice_type,))
    voice_rows = cur.fetchall()
    conn.close()

    with open(TEXT_LINES_PATH, "r", encoding="utf-8") as f:
        reader = csv.reader(f, delimiter='|')
        entries = [row for row in reader if len(row) == 2]

    for line_name, text in entries:
        print(f"\n=== Matching for: {line_name} ===")
        print(f"Text: {text}")

        matches = get_best_matches(text, voice_rows, top_k=top_k)

        for k, f, t in matches:
            print(f"[key={k}] {f} | {t}")