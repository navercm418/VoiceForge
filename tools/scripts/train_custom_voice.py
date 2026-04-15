import os
import sys
import csv
import torch
import soundfile as sf
from qwen_tts import Qwen3TTSModel

SCRIPT_DIR = os.path.dirname(__file__)
ROOT_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
TEXT_LINES_PATH = os.path.join(SCRIPT_DIR, "textLines.txt")

# ---------------------------------------
# MAIN TRAINING FUNCTION
# ---------------------------------------
def train_voice(voice_type: str):

    voice_type = voice_type.lower()

    REFERENCE_WAV_DIR = os.path.join(ROOT_DIR, "data", "extractedwavs", voice_type)
    OUTPUT_DIR = os.path.join(ROOT_DIR, "generated", voice_type)
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    print(f"Voice type: {voice_type}")
    print(f"Reference WAV folder: {REFERENCE_WAV_DIR}")
    print(f"Output folder: {OUTPUT_DIR}")

    # ---------------------------------------
    # Load Qwen model
    # ---------------------------------------
    print("Loading Qwen model...")
    clone_model = Qwen3TTSModel.from_pretrained(
        "Qwen/Qwen3-TTS-12Hz-1.7B-Base",
        device_map="cuda:0",
        dtype=torch.bfloat16,
        attn_implementation=None,
    )

    # ---------------------------------------
    # Load text lines
    # ---------------------------------------
    print("Loading textLines.txt...")
    with open(TEXT_LINES_PATH, "r", encoding="utf-8") as f:
        reader = csv.reader(f, delimiter='|')
        text_entries = [row for row in reader if len(row) == 2]

    print(f"Loaded {len(text_entries)} lines.")

    # ---------------------------------------
    # Load reference WAVs + transcripts
    # ---------------------------------------
    reference_items = []

    if os.path.isdir(REFERENCE_WAV_DIR):
        for file in os.listdir(REFERENCE_WAV_DIR):
            if file.lower().endswith(".wav"):
                wav_path = os.path.join(REFERENCE_WAV_DIR, file)

                base, _ = os.path.splitext(wav_path)
                txt_path = base + ".txt"

                if not os.path.isfile(txt_path):
                    print(f"Missing transcript for {wav_path}")
                    continue

                with open(txt_path, "r", encoding="utf-8") as f:
                    ref_text = f.read().strip()

                reference_items.append((wav_path, ref_text))

    if not reference_items:
        raise RuntimeError(f"No valid WAV+TXT pairs found in {REFERENCE_WAV_DIR}")

    print(f"Loaded {len(reference_items)} reference WAV+TXT pairs.")

    # ---------------------------------------
    # Pre-build prompts
    # ---------------------------------------
    reference_prompts = []

    for wav_path, ref_text in reference_items:
        prompt = clone_model.create_voice_clone_prompt(
            ref_audio=wav_path,
            ref_text=ref_text,
            x_vector_only_mode=False
        )
        reference_prompts.append((wav_path, ref_text, prompt))

    print(f"Built {len(reference_prompts)} voice clone prompts.")

    # ---------------------------------------
    # MAIN GENERATION LOOP
    # ---------------------------------------
    for line_file, line_text in text_entries:

        safe_name = line_file.strip()
        line_folder = os.path.join(OUTPUT_DIR, safe_name)
        os.makedirs(line_folder, exist_ok=True)

        print(f"\n=== Generating line: {safe_name} ===")
        print(f"Text: {line_text}")

        for idx, (wav_path, ref_text, prompt) in enumerate(reference_prompts):
            numbered_folder = os.path.join(line_folder, f"{idx+1}")
            os.makedirs(numbered_folder, exist_ok=True)

            try:
                wavs, sr = clone_model.generate_voice_clone(
                    text=line_text,
                    language="English",
                    voice_clone_prompt=prompt
                )

                out_path = os.path.join(numbered_folder, f"{safe_name}.wav")
                sf.write(out_path, wavs[0], sr)

                print(f"Generated: {out_path}")

            except Exception as e:
                print(f"Error using reference {wav_path}: {e}")

# ---------------------------------------
# CLI ENTRY POINT
# ---------------------------------------
if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python train_custom_voice.py <voiceType>")
        sys.exit(1)

    train_voice(sys.argv[1])
