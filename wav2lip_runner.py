from __future__ import annotations
import os, shutil, subprocess
from pathlib import Path
from media_tools import find_exe, normalize_audio, stage_face, mux_subtitles, probe_duration, create_srt


def run_wav2lip(*, repo_dir: str, python_exe: str, checkpoint: str, sfd_checkpoint: str,
                ffmpeg_path: str, presenter_path: str, audio_path: str, narration_text: str,
                output_path: str, work_dir: str = r"C:\Wav2Lip\work", pads_bottom: int = 20,
                resize_factor: int = 1, progress=None) -> str:
    def say(s):
        if progress: progress(s)
    repo = Path(repo_dir).expanduser().resolve()
    inference = repo / "inference.py"
    py = Path(python_exe).expanduser().resolve()
    ckpt = Path(checkpoint).expanduser().resolve()
    sfd = Path(sfd_checkpoint).expanduser().resolve()
    if not inference.is_file(): raise FileNotFoundError(f"Wav2Lip inference.py not found: {inference}")
    if not py.is_file(): raise FileNotFoundError(f"Wav2Lip Python environment not found: {py}. Run install_wav2lip_c_drive.bat first.")
    if not ckpt.is_file(): raise FileNotFoundError(f"Wav2Lip model checkpoint not found: {ckpt}. Follow CHECKPOINT_DOWNLOAD_GUIDE.txt.")
    if not sfd.is_file(): raise FileNotFoundError(f"Face detector checkpoint missing: {sfd}. Run install_wav2lip_c_drive.bat again.")
    ffmpeg = find_exe("ffmpeg", ffmpeg_path)
    ffprobe = find_exe("ffprobe", str(Path(ffmpeg).with_name("ffprobe.exe")) if Path(ffmpeg).suffix.lower()==".exe" and Path(ffmpeg).with_name("ffprobe.exe").exists() else "")
    work = Path(work_dir)
    work.mkdir(parents=True, exist_ok=True)
    (repo / "temp").mkdir(exist_ok=True)
    raw = work / "raw_lipsync.mp4"
    staged_audio = work / "narration_16khz.wav"
    say("Preparing presenter input and 16 kHz mono narration audio...")
    face = stage_face(presenter_path, str(work), ffmpeg)
    normalize_audio(ffmpeg, audio_path, str(staged_audio))
    env = os.environ.copy()
    env["PATH"] = str(Path(ffmpeg).parent) + os.pathsep + env.get("PATH", "")
    cmd = [str(py), "-u", "inference.py", "--checkpoint_path", str(ckpt), "--face", face,
           "--audio", str(staged_audio), "--outfile", str(raw), "--pads", "0", str(int(pads_bottom)), "0", "0",
           "--face_det_batch_size", "4", "--wav2lip_batch_size", "16"]
    if int(resize_factor) > 1 and face.lower().endswith(".mp4"):
        cmd.extend(["--resize_factor", str(int(resize_factor))])
    say("Running Wav2Lip neural inference. CPU rendering can take several minutes; a supported NVIDIA GPU is faster.")
    process = subprocess.Popen(cmd, cwd=str(repo), env=env, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                               errors="replace", bufsize=1)
    collected = []
    if process.stdout is not None:
        for line in process.stdout:
            clean = line.strip()
            if clean:
                collected.append(clean)
                if progress:
                    progress(clean)
    return_code = process.wait()
    if return_code:
        raise RuntimeError("Wav2Lip inference failed (exit code " + str(return_code) + "). Last output:\n" + "\n".join(collected[-80:]))
    if not raw.is_file() or raw.stat().st_size < 10000:
        raise RuntimeError("Wav2Lip completed without creating its output MP4. Check the face, checkpoint and FFmpeg installation.")
    say("Creating timed subtitles and adding them to the lip-synced MP4...")
    duration = probe_duration(ffprobe, str(raw))
    final = Path(output_path).expanduser().resolve()
    final.parent.mkdir(parents=True, exist_ok=True)
    srt = final.with_suffix(".srt")
    create_srt(narration_text, duration, str(srt), 10)
    mux_subtitles(ffmpeg, str(raw), str(srt), str(final), env=env)
    say(f"Finished: {final}")
    return str(final)
