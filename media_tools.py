from __future__ import annotations
import re, shutil, subprocess
from pathlib import Path
from PIL import Image


def find_exe(name: str, configured: str = "") -> str:
    if configured:
        p = Path(configured).expanduser()
        if p.is_file():
            return str(p.resolve())
        found = shutil.which(configured)
        if found:
            return found
        raise FileNotFoundError(f"{name} executable not found: {configured}")
    found = shutil.which(name)
    if found:
        return found
    candidates = [rf"C:\ffmpeg\bin\{name}.exe", rf"C:\Program Files\ffmpeg\bin\{name}.exe", rf"C:\Wav2Lip\ffmpeg\bin\{name}.exe"]
    for candidate in candidates:
        if Path(candidate).is_file():
            return candidate
    raise FileNotFoundError(f"{name} was not found. Install FFmpeg and add its bin folder to PATH, or set the full path in Settings.")


def run_ffmpeg(command: list[str], env=None):
    result = subprocess.run(command, capture_output=True, text=True, env=env)
    if result.returncode != 0:
        raise RuntimeError((result.stderr or result.stdout or "FFmpeg failed")[-5000:])
    return result


def normalize_audio(ffmpeg: str, source: str, target: str, env=None) -> str:
    run_ffmpeg([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", source,
                "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", target], env=env)
    if not Path(target).is_file() or Path(target).stat().st_size < 1000:
        raise RuntimeError("FFmpeg did not create a usable 16 kHz mono narration WAV.")
    return target


def stage_face(source: str, target_dir: str, ffmpeg: str, env=None) -> str:
    src = Path(source).resolve()
    if not src.is_file():
        raise FileNotFoundError(f"Presenter file not found: {src}")
    target_root = Path(target_dir)
    target_root.mkdir(parents=True, exist_ok=True)
    if src.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".bmp"}:
        target = target_root / "face.jpg"
        with Image.open(src) as im:
            im = im.convert("RGB")
            im.thumbnail((1280, 1280), Image.Resampling.LANCZOS)
            im.save(target, "JPEG", quality=95)
        return str(target)
    if src.suffix.lower() in {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"}:
        target = target_root / "face.mp4"
        # Normalize to a common decoder-friendly profile. Preserve original audio only as visual source; Wav2Lip replaces it.
        run_ffmpeg([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(src),
                    "-vf", "scale='min(1280,iw)':-2", "-r", "25", "-an", "-c:v", "libx264",
                    "-preset", "veryfast", "-pix_fmt", "yuv420p", str(target)], env=env)
        return str(target)
    raise ValueError("Choose a JPG, PNG, WEBP, MP4, MOV, MKV, AVI or WEBM presenter file.")


def probe_duration(ffprobe: str, media_path: str) -> float:
    result = subprocess.run([ffprobe, "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", media_path], capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError("Could not read output duration: " + (result.stderr or "ffprobe failed")[-1000:])
    return max(0.1, float(result.stdout.strip()))


def _srt_stamp(seconds: float) -> str:
    ms = max(0, int(seconds * 1000))
    h, rem = divmod(ms, 3600000); m, rem = divmod(rem, 60000); s, milli = divmod(rem, 1000)
    return f"{h:02}:{m:02}:{s:02},{milli:03}"


def create_srt(text: str, duration: float, target: str, words_per_caption: int = 10) -> str:
    words = re.findall(r"\S+", text)
    if not words:
        raise ValueError("No narration text available for captions.")
    chunks = [words[i:i + max(3, words_per_caption)] for i in range(0, len(words), max(3, words_per_caption))]
    weight = sum(len(c) for c in chunks)
    cursor, rows = 0.0, []
    for i, chunk in enumerate(chunks, 1):
        seg = duration * len(chunk) / weight
        start, end = cursor, min(duration, cursor + seg)
        rows.extend([str(i), f"{_srt_stamp(start)} --> {_srt_stamp(end)}", " ".join(chunk), ""])
        cursor = end
    Path(target).write_text("\n".join(rows), encoding="utf-8-sig")
    return target


def mux_subtitles(ffmpeg: str, raw_video: str, srt_path: str, output_path: str, env=None) -> str:
    # Soft subtitles in MP4, so YouTube/editor can toggle them. Video is not re-encoded.
    run_ffmpeg([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", raw_video, "-i", srt_path,
                "-map", "0:v:0", "-map", "0:a:0?", "-map", "1:s:0", "-c:v", "copy",
                "-c:a", "aac", "-b:a", "192k", "-c:s", "mov_text", "-metadata:s:s:0", "language=eng",
                "-movflags", "+faststart", "-shortest", output_path], env=env)
    if not Path(output_path).is_file() or Path(output_path).stat().st_size < 10000:
        raise RuntimeError("Final MP4 was not created or appears incomplete.")
    return output_path
