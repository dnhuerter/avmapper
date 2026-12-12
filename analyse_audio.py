"""Audio analysis with local models; runs in its own venv .venv-analysis (see README).

Usage: python analyse_audio.py <audio file> [ffmpeg path]  → one JSON line on stdout.
Each model is optional: if it is missing or fails, only its field is missing.
- PANNs (AudioSet sound events), model from zenodo
- Brouhaha (speech, SNR, C50 reverb), checkpoint from its GitHub repo
- DNSMOS (speech quality 1-5), ONNX model from microsoft/DNS-Challenge
"""
import json
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

CACHE = Path.home() / ".cache" / "avmapper"
MODELS = {
    "class_labels_indices.csv": "http://storage.googleapis.com/us_audioset/youtube_corpus/v1/csv/class_labels_indices.csv",
    "Cnn14_mAP=0.431.pth": "https://zenodo.org/record/3987831/files/Cnn14_mAP%3D0.431.pth?download=1",
    "brouhaha.ckpt": "https://raw.githubusercontent.com/marianne-m/brouhaha-vad/main/models/best/checkpoints/best.ckpt",
    "sig_bak_ovr.onnx": "https://raw.githubusercontent.com/microsoft/DNS-Challenge/master/DNSMOS/DNSMOS/sig_bak_ovr.onnx",
}


def model(name: str, folder: Path = CACHE) -> Path:
    path = folder / name
    if not path.exists():
        folder.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".part")
        urllib.request.urlretrieve(MODELS[name], tmp)
        tmp.rename(path)
    return path


def panns(audio_path: str) -> list:
    import librosa
    panns_dir = Path.home() / "panns_data"  # panns_inference expects both exactly there
    model("class_labels_indices.csv", panns_dir)
    model("Cnn14_mAP=0.431.pth", panns_dir)
    from panns_inference import AudioTagging
    from panns_inference.config import labels
    audio, _ = librosa.load(audio_path, sr=32000, mono=True, duration=600)
    scores, _ = AudioTagging(device="cpu").inference(audio[None, :])
    return sorted([(lb, round(float(x), 3)) for lb, x in zip(labels, scores[0]) if x >= 0.02], key=lambda x: -x[1])


def brouhaha(audio_path: str) -> dict:
    import numpy as np
    from brouhaha.pipeline import RegressiveActivityDetectionPipeline
    from pyannote.audio import Model
    net = Model.from_pretrained(str(model("brouhaha.ckpt")), strict=False)
    out = RegressiveActivityDetectionPipeline(segmentation=net)({"uri": "x", "audio": audio_path})
    speech = [(round(s.start, 2), round(s.end, 2)) for s in out["annotation"].itersegments()]
    snr, c50 = np.asarray(out["snr"]), np.asarray(out["c50"])
    # average over speech frames only: pauses distort SNR and C50
    import soundfile as sf
    step = sf.info(audio_path).duration / len(snr) if len(snr) else 0.0
    mask = np.zeros(len(snr), dtype=bool)
    for a, b in speech:
        mask[int(a / step):int(b / step) + 1] = True
    if not mask.any():
        return {"speech": [], "snr_db": None, "c50_db": None}
    return {"speech": speech, "snr_db": round(float(snr[mask].mean()), 1), "c50_db": round(float(c50[mask].mean()), 1)}


def dnsmos(audio_path: str, speech: list | None) -> dict | None:
    import librosa
    import numpy as np
    import onnxruntime as ort
    audio, sr = librosa.load(audio_path, sr=16000, mono=True)
    if speech:  # rate speech passages only
        audio = np.concatenate([audio[int(a * sr):int(b * sr)] for a, b in speech])
    win = int(9.01 * sr)
    if len(audio) < sr * 3:
        return None
    if len(audio) < win:
        audio = np.pad(audio, (0, win - len(audio)), mode="wrap")
    sess = ort.InferenceSession(str(model("sig_bak_ovr.onnx")))
    starts = range(0, len(audio) - win + 1, sr)[:600]  # shortcut: at most 600 windows, enough for one score
    raw = np.array([sess.run(None, {"input_1": audio[s:s + win][None, :].astype("float32")})[0][0] for s in starts])
    sig, bak, ovr = raw.mean(axis=0)
    # polynomial correction from dnsmos_local.py (not personalized)
    fit = lambda c, x: float(np.poly1d(c)(x))  # noqa: E731
    return {"sig": round(fit([-0.08397278, 1.22083953, 0.0052439], sig), 2),
            "bak": round(fit([-0.13166888, 1.60915514, -0.39604546], bak), 2),
            "ovr": round(fit([-0.06766283, 1.11546468, 0.04602535], ovr), 2)}


def main(source: str, ffmpeg: str = "ffmpeg") -> dict:
    result: dict = {"errors": {}}
    # uniform 16 kHz mono WAV, so all three models can read M4A, Opus and the like
    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    tmp.close()
    subprocess.run([ffmpeg, "-v", "error", "-y", "-i", source, "-ac", "1", "-ar", "16000", tmp.name], check=True)
    try:
        return _analyse(tmp.name, result)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def _analyse(audio_path: str, result: dict) -> dict:
    for key, fn in [("tags", lambda: panns(audio_path)), ("brouhaha", lambda: brouhaha(audio_path))]:
        try:
            result[key] = fn()
        except Exception as exc:
            result["errors"][key] = repr(exc)[:200]
    try:
        result["dnsmos"] = dnsmos(audio_path, (result.get("brouhaha") or {}).get("speech"))
    except Exception as exc:
        result["errors"]["dnsmos"] = repr(exc)[:200]
    return result


if __name__ == "__main__":
    print(json.dumps(main(*sys.argv[1:3])))
