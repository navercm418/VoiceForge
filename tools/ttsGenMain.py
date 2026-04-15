import os
import csv
import shutil
import subprocess

# Import your modules directly
from scripts.textMatcher import get_best_matches
from BsaBrowser.bsaExtract import extract_audio
from scripts.train_custom_voice import train_voice

SCRIPT_DIR = os.path.dirname(__file__)
TEXT_LINES_PATH = os.path.join(SCRIPT_DIR, "scripts", "textLines.txt")

# ---------------------------------------
# CLEANUP FUNCTION
# ---------------------------------------
def clear_extracted_wavs(voice_type: str):
    # Go up two levels: tools/ → qwenTts/
    root_dir = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    folder = os.path.join(root_dir, "data", "extractedwavs", voice_type)

    print(f"\n[Cleanup] Root dir: {root_dir}")
    print(f"[Cleanup] Target folder: {folder}")

    if os.path.isdir(folder):
        print(f"[Cleanup] Clearing folder: {folder}")
        shutil.rmtree(folder)

    os.makedirs(folder, exist_ok=True)
    print(f"[Cleanup] Ready: {folder}")

# STEP 5: Skyrim-formatting WAVs (recursive)
def skyrim_format_wavs(root_folder: str, gain_db: float = -4.5):
    """
    Recursively walks through all subfolders of root_folder,
    finds every WAV file, and Skyrim-formats it using SoX.
    """
    print("\n=== STEP 5: Skyrim-formatting WAVs (recursive) ===")

    for current_path, dirs, files in os.walk(root_folder):
        for filename in files:
            if filename.lower().endswith(".wav"):
                src = os.path.join(current_path, filename)
                tmp = os.path.join(current_path, "_tmp_" + filename)

                cmd = [
                    "sox",
                    src,
                    "-b", "16",
                    tmp,
                    "gain", str(gain_db),
                    "channels", "1",
                    "rate", "44100"
                ]

                subprocess.run(cmd, check=True)
                os.replace(tmp, src)

                print(f"Formatted: {src}")

# ---------------------------------------
# MAIN PIPELINE
# ---------------------------------------
def run_pipeline(voice_type: str, match_count: int):

    # STEP 0 — CLEANUP
    clear_extracted_wavs(voice_type)

    print("\n=== STEP 1: Loading text lines ===")

    with open(TEXT_LINES_PATH, "r", encoding="utf-8") as f:
        reader = csv.reader(f, delimiter='|')
        entries = [row for row in reader if len(row) == 2]

    print(f"Loaded {len(entries)} lines from textLines.txt")

    # ---------------------------------------
    # STEP 2: MATCHING
    # ---------------------------------------
    print("\n=== STEP 2: Running matcher ===")

    all_matches = {}  # { lineName: [(file, text), ...] }

    for line_name, text in entries:
        print(f"\nMatching for: {line_name}")
        matches = get_best_matches(text, voice_type, top_k=match_count)
        all_matches[line_name] = matches

        for f, t in matches:
            print(f"  {f} | {t}")

    # ---------------------------------------
    # STEP 3: EXTRACTION
    # ---------------------------------------
    print("\n=== STEP 3: Extracting WAVs ===")

    print("\n=== DEBUG: MATCH SUMMARY ===")
    for line_name, matches in all_matches.items():
        print(f"{line_name}: {len(matches)} matches")

    for line_name, matches in all_matches.items():
        for wav_file, transcript in matches:
            print(f"Extracting: {wav_file}")
            extract_audio(voice_type, wav_file)

    # ---------------------------------------
    # STEP 4: TTS GENERATION
    print("\n=== STEP 4: Running TTS trainer ===")
    train_voice(voice_type)

    # STEP 5: Skyrim formatting
    output_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "generated"))
    skyrim_format_wavs(output_root)

    print("\n=== DONE! ===")
    print(f"Generated TTS is in: tools/generated/{voice_type}/")


# ---------------------------------------
# CLI ENTRY POINT
# ---------------------------------------
if __name__ == "__main__":
    import sys

    if len(sys.argv) < 3:
        print("Usage: python ttsGenMain.py <voiceType> <matchCount>")
        sys.exit(1)

    voice_type = sys.argv[1].lower()
    match_count = int(sys.argv[2])

    run_pipeline(voice_type, match_count)
