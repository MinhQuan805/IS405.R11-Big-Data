"""Sinh giọng đọc từng câu của script.json bằng VieNeu, rồi ghép theo chương.

Chạy bằng venv TTS:  temp/cache/tts-venv/Scripts/python tools/tts.py [--only c00,c01]
Đầu ra:
  render-assets/audio/<chapter>.wav   (một file mỗi chương)
  data/timing.json                    (mốc ms của từng câu, từng cảnh, theo chương)
Câu đã sinh được cache theo hash nội dung ở audio/lines/, chạy lại chỉ sinh câu mới hoặc đã sửa.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
SR = 24000
GAP_LINE = 0.32      # nghỉ giữa hai câu trong một cảnh
HEAD_SCENE = 0.45    # nghỉ đầu cảnh để hình vào trước lời
TAIL_SCENE = 0.9     # nghỉ cuối cảnh để người xem kịp đọc
CHAPTER_CARD = 3.2   # thẻ tên chương, không lời

# Phiên âm cho thuật ngữ tiếng Anh; khóa dài đặt trước để thay trước.
PRONOUNCE = {
    "code not in catalog": "cốt nót in ca ta lóc",
    "longest title phrase": "long gét tai tồ phờ rây",
    "cutoff floor lag-1": "cát óp phlo lắc một",
    "chương trình-năm": "chương trình năm",
    "lag-1": "lắc một",
    "20-2": "hai mươi gạch hai",
    "21-2": "hai mốt gạch hai",
    "100.0": "một trăm chấm không",
    "5.2": "năm chấm hai",
    "COO": "xê ô ô",
    "score prior delta": "sờ co prai ơ đen ta",
    "Google Trends": "gu gồ tren",
    "max interest": "mác in tơ rét",
    "clean issue": "cờ lin ít su",
    "scope reason": "sờ cốp ri dơn",
    "unique code": "diu ních cốt",
    "exact title": "ích dắc tai tồ",
    "cutoff rank": "cát óp ranh",
    "score prior": "sờ co prai ơ",
    "prog prior": "prốc prai ơ",
    "log loss": "lóc lót",
    "K fold": "ca phôn",
    "LightGBM": "lai gi bi em",
    "ambiguous": "em bi gu ợt",
    "bootstrap": "bút sờ tráp",
    "smoothing": "sờ mút thinh",
    "conformal": "con phó mồ",
    "Spearman": "sờ pia men",
    "frontend": "phờ ron en",
    "backend": "bách en",
    "Fetcher": "phét chơ",
    "Cleaner": "cờ li nơ",
    "Modeler": "mó đơ lơ",
    "holdout": "hôn đao",
    "schema": "sờ ki ma",
    "silver": "xiu vơ",
    "Spark": "sờ pác",
    "sigma": "xích ma",
    "logit": "lô git",
    "scale": "sờ kêu",
    "JSON": "chây sơn",
    "PACF": "pê a xê ép",
    "RMSE": "a em ét i",
    "seed": "xít",
    "gold": "gôn",
    "null": "nồ",
    "gain": "ghên",
    "rank": "ranh",
    "CDF": "xê đê ép",
    "CQR": "xê kiu a",
    "MAE": "em a i",
    "API": "ây pi ai",
    "yoy": "oai âu oai",
    "top": "tóp",
    "lag": "lắc",
    "mu": "muy",
}
_PATTERN = re.compile(
    "|".join(r"(?<![\wÀ-ỹ])" + re.escape(k) + r"(?![\wÀ-ỹ])" for k in PRONOUNCE), re.IGNORECASE
)
_LOWER = {k.lower(): v for k, v in PRONOUNCE.items()}


def speakable(text: str) -> str:
    text = _PATTERN.sub(lambda m: _LOWER[m.group(0).lower()], text)
    text = text.replace("−", "trừ ")
    # Chữ cái đơn đứng riêng: X, Y, k
    text = re.sub(r"(?<![\wÀ-ỹ])X(?![\wÀ-ỹ])", "ích", text)
    text = re.sub(r"(?<![\wÀ-ỹ])Y(?![\wÀ-ỹ])", "y", text)
    text = re.sub(r"(?<![\wÀ-ỹ])k(?![\wÀ-ỹ])", "ca", text)
    return text


def to_mono_sr(wav, sr):
    wav = np.asarray(wav, dtype=np.float32)
    if wav.ndim > 1:
        wav = wav.mean(axis=1)
    if sr != SR:
        import soxr
        wav = soxr.resample(wav, sr, SR)
    return wav


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="", help="danh sách chương, ví dụ c00,c01")
    ap.add_argument("--voice", default=None)
    args = ap.parse_args()

    script = json.loads((ROOT / "script.json").read_text(encoding="utf-8"))
    voice = args.voice or script["voice"]
    only = set(filter(None, args.only.split(",")))

    cache = ROOT / "audio" / "lines"
    cache.mkdir(parents=True, exist_ok=True)
    out_audio = ROOT / "render-assets" / "audio"
    out_audio.mkdir(parents=True, exist_ok=True)
    timing_path = ROOT / "data" / "timing.json"
    timing = json.loads(timing_path.read_text(encoding="utf-8")) if timing_path.exists() else {}

    tts = None
    for ch in script["chapters"]:
        if only and ch["id"] not in only:
            continue
        pieces = [np.zeros(int(CHAPTER_CARD * SR), np.float32)]
        t = CHAPTER_CARD
        scenes = []
        for sc in ch["scenes"]:
            sc_start = t
            pieces.append(np.zeros(int(HEAD_SCENE * SR), np.float32))
            t += HEAD_SCENE
            lines = []
            for i, line in enumerate(sc["lines"]):
                say = speakable(line)
                key = hashlib.sha1(f"{voice}|{say}".encode()).hexdigest()[:16]
                f = cache / f"{key}.wav"
                if not f.exists():
                    if tts is None:
                        from vieneu import Vieneu
                        tts = Vieneu()
                    wav = tts.infer(say, voice=voice)
                    sr = getattr(tts, "sample_rate", 24000)
                    sf.write(str(f), to_mono_sr(wav, sr), SR)
                    print(f"  + {sc['id']}#{i}: {line[:60]}")
                wav, sr = sf.read(str(f), dtype="float32")
                wav = to_mono_sr(wav, sr)
                dur = len(wav) / SR
                lines.append({"text": line, "startMs": round(t * 1000), "endMs": round((t + dur) * 1000)})
                pieces.append(wav)
                t += dur
                if i < len(sc["lines"]) - 1:
                    pieces.append(np.zeros(int(GAP_LINE * SR), np.float32))
                    t += GAP_LINE
            pieces.append(np.zeros(int(TAIL_SCENE * SR), np.float32))
            t += TAIL_SCENE
            scenes.append({"id": sc["id"], "startMs": round(sc_start * 1000), "endMs": round(t * 1000), "lines": lines})
        audio = np.concatenate(pieces)
        peak = float(np.abs(audio).max()) or 1.0
        sf.write(str(out_audio / f"{ch['id']}.wav"), audio * (0.89 / peak), SR)
        timing[ch["id"]] = {"title": ch["title"], "no": ch["no"], "durationMs": round(t * 1000), "scenes": scenes}
        print(f"{ch['id']}: {t:.1f}s")
        timing_path.write_text(json.dumps(timing, ensure_ascii=False, indent=1), encoding="utf-8")

    total = sum(v["durationMs"] for v in timing.values()) / 1000
    print(f"Tổng: {total/60:.1f} phút")


if __name__ == "__main__":
    main()
