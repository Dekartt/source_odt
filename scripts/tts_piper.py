import json
import os
import re
import subprocess
import sys
import wave

from piper_tts.config import SynthesisConfig
from piper_tts.voice import PiperVoice

ROOT = r"C:\Users\1111\3in1_docs"
SPEC_PATH = os.path.join(ROOT, "docs", "docs_spec.json")
DICT_PATH = os.path.join(ROOT, "docs", "pronunciation_dict.json")
MODEL_PATH = os.path.join(ROOT, "sandbox", "_models", "ru_RU-irina-medium.onnx")
CONFIG_PATH = os.path.join(ROOT, "sandbox", "_models", "ru_RU-irina-medium.onnx.json")


def load_pairs():
    with open(DICT_PATH, "r", encoding="utf-8") as f:
        d = json.load(f)
    pairs = []
    for items in d.get("categories", {}).values():
        for item in items:
            term = str(item["term"])
            spoken = str(item["spoken"]).replace("\u0301", "")
            pairs.append((term, spoken))
    pairs.sort(key=lambda x: len(x[0]), reverse=True)
    return pairs


def normalize_tts_text(text: str, pairs) -> str:
    res = text
    for term, spoken in pairs:
        escaped = re.escape(term)
        pattern = rf"(?<!\w){escaped}(?!\w)"
        res = re.sub(pattern, spoken, res)
    res = res.replace("на назначение исполняющий обязанности", "на назначение исполняющего обязанности")
    res = res.replace("полное фамилию, имя, отчество", "полные фамилию, имя, отчество")
    res = res.replace("→", ", затем ")
    res = res.replace("«", "").replace("»", "")
    res = res.replace(" — ", ", ")
    return res


def get_ffprobe_path() -> str:
    where = subprocess.run(["where", "ffmpeg"], capture_output=True, text=True, check=True)
    ffmpeg_dir = os.path.dirname(where.stdout.splitlines()[0].strip())
    ffprobe = os.path.join(ffmpeg_dir, "ffprobe.exe")
    return ffprobe if os.path.exists(ffprobe) else "ffprobe"


def main(module_id: str):
    if not os.path.exists(MODEL_PATH):
        raise FileNotFoundError(f"Piper model not found: {MODEL_PATH}")

    with open(SPEC_PATH, "r", encoding="utf-8") as f:
        spec = json.load(f)
    module = next((m for m in spec.get("modules", []) if m["module_id"] == module_id), None)
    if not module:
        raise ValueError(f"Module {module_id} not found")

    voice = PiperVoice.load(MODEL_PATH, config_path=CONFIG_PATH)
    syn_cfg = SynthesisConfig(
        length_scale=1.02,
        noise_scale=0.55,
        noise_w_scale=0.75,
        normalize_audio=True,
        sentence_silence=0.25,
    )

    pairs = load_pairs()
    out_dir = os.path.join(ROOT, "sandbox", "_audio", module_id)
    os.makedirs(out_dir, exist_ok=True)
    ffprobe = get_ffprobe_path()

    durations = {}
    for step in module["steps"]:
        sid = step["step_id"]
        tts_text = normalize_tts_text(step["voiceover"], pairs)
        raw_wav = os.path.join(out_dir, f"{sid}_raw.wav")
        wav_path = os.path.join(out_dir, f"{sid}.wav")

        with wave.open(raw_wav, "wb") as wf:
            voice.synthesize_wav(tts_text, wf, syn_config=syn_cfg, set_wav_format=True)

        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", raw_wav, "-ar", "44100", "-ac", "2", wav_path],
            check=True,
        )
        if os.path.exists(raw_wav):
            os.remove(raw_wav)

        p = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", wav_path],
            capture_output=True,
            text=True,
            check=True,
        )
        dur = round(float(p.stdout.strip()), 3)
        vol = subprocess.run(["ffmpeg", "-i", wav_path, "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True)
        vinfo = " | ".join(l.strip() for l in vol.stderr.splitlines() if "mean_volume" in l or "max_volume" in l)
        print(f"[{sid}] {dur:.2f}s | {vinfo}", flush=True)
        print(f"    {tts_text}", flush=True)

        durations[sid] = {
            "step_id": sid,
            "wav_path": wav_path,
            "duration_sec": dur,
            "tts_text": tts_text,
        }

    dur_json = os.path.join(out_dir, "durations.json")
    with open(dur_json, "w", encoding="utf-8", newline="\n") as f:
        json.dump(durations, f, ensure_ascii=False, indent=2)
    print(f"Saved {dur_json}")


if __name__ == "__main__":
    mid = sys.argv[1] if len(sys.argv) > 1 else "M01"
    main(mid)
