import os
import subprocess
import tempfile
import shutil

# ---------------------------------------
# RELATIVE PATHS
# ---------------------------------------
SCRIPT_DIR = os.path.dirname(__file__)
ROOT_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))

BSAB = os.path.join(ROOT_DIR, "tools", "BsaBrowser", "bsab.exe")
BSA_PATH = os.path.join(ROOT_DIR, "tools", "BsaBrowser", "Skyrim - Voices_en0.bsa")
LIPFUZER = os.path.join(ROOT_DIR, "tools", "fuzer", "LIPFuzer.exe")
FFMPEG = os.path.join(ROOT_DIR, "tools", "ffmpeg", "bin", "ffmpeg.exe")

def extract_audio(voice_type, target_file):
    """
    Extracts a Skyrim voice line from the BSA, unfuzes it,
    converts to WAV, and returns the final WAV path.
    """

    # Output folder: data/extractedwavs/<voiceType>
    output_dir = os.path.join(ROOT_DIR, "data", "extractedwavs", voice_type)
    os.makedirs(output_dir, exist_ok=True)

    # Correct bsab filter
    filter_str = f"\\{voice_type}\\{target_file.replace('.fuz','')}"

    with tempfile.TemporaryDirectory() as tmpdir:
        # Step 1: Extract FUZ
        cmd = [
            BSAB,
            "-e:N",
            "-f", filter_str,
            BSA_PATH,
            tmpdir
        ]

        subprocess.run(cmd, check=True)

        extracted_fuz = os.path.join(tmpdir, target_file)
        if not os.path.isfile(extracted_fuz):
            print("ERROR: File not extracted:", filter_str)
            return None

        # Step 2: Unfuz → XWM + LIP
        unfuz_cmd = [
            LIPFUZER,
            "-s", tmpdir,
            "-d", tmpdir,
            "-u"
        ]

        subprocess.run(unfuz_cmd, check=True)

        # Step 3: Move XWM + LIP to output folder
        xwm_path = None

        for f in os.listdir(tmpdir):
            src = os.path.join(tmpdir, f)

            if f.lower().endswith(".xwm"):
                xwm_path = os.path.join(output_dir, f)

            if f.lower().endswith(".xwm") or f.lower().endswith(".lip"):
                dst = os.path.join(output_dir, f)
                shutil.move(src, dst)

        if not xwm_path:
            print("ERROR: No XWM found after unfuz.")
            return None

        # Step 4: Convert XWM → WAV
        wav_out = os.path.join(
            output_dir,
            target_file.replace(".fuz", ".wav")
        )

        ff_cmd = [
            FFMPEG,
            "-y",
            "-i", xwm_path,
            wav_out
        ]

        subprocess.run(ff_cmd, check=True)
        print("Saved WAV:", wav_out)

        # Step 5: Cleanup — delete .xwm and .lip
        for f in os.listdir(output_dir):
            if f.lower().endswith(".xwm") or f.lower().endswith(".lip"):
                try:
                    os.remove(os.path.join(output_dir, f))
                except Exception:
                    pass

        return wav_out

# ---------------------------------------
# CLI MODE (still works)
# ---------------------------------------
if __name__ == "__main__":
    import sys
    if len(sys.argv) != 3:
        print("Usage: python bsaExtract.py <voiceType> <fileName.fuz>")
        sys.exit(1)

    voice = sys.argv[1]
    file = sys.argv[2]

    wav = extract_audio(voice, file)
    print("WAV saved at:", wav)
