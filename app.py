from __future__ import annotations
import json, os, queue, re, shutil, subprocess, threading, time
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from blog_reader import fetch_posts, fetch_post_url
from speech import list_voices, synthesize
from wav2lip_runner import run_wav2lip

APP_DIR = Path(__file__).resolve().parent
CONFIG_PATH = APP_DIR / "config.json"
DEFAULTS = {
    "blog_url": "https://honeyvig.blogspot.com/",
    "wav2lip_repo": r"C:\Wav2Lip\repo",
    "wav2lip_python": r"C:\Wav2Lip\.venv\Scripts\python.exe",
    "wav2lip_checkpoint": r"C:\Wav2Lip\checkpoints\wav2lip_gan.pth",
    "sfd_checkpoint": r"C:\Wav2Lip\repo\face_detection\detection\sfd\s3fd.pth",
    "ffmpeg": "",
    "work_dir": r"C:\Wav2Lip\work",
    "output_dir": r"C:\HoneyVig_TalkingVideos",
    "presenter": str(APP_DIR / "assets" / "default_male_presenter.png"),
    "voice_id": "",
    "voice_name": "",
    "voice_rate": 165,
    "pads_bottom": 20,
    "resize_factor": 1
}


def load_config():
    data = DEFAULTS.copy()
    if CONFIG_PATH.exists():
        try:
            saved = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(saved, dict): data.update(saved)
        except Exception:
            pass
    return data


def save_config(data):
    CONFIG_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")


def safe_name(text: str) -> str:
    text = re.sub(r"[^A-Za-z0-9._-]+", "_", text.strip())
    return text.strip("._-")[:80] or "honeyvig_tutorial"


class HoneyVigStudio(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("HoneyVig Wav2Lip Desktop Studio")
        self.geometry("1180x860")
        self.minsize(980, 720)
        self.configure(bg="#edf2f7")
        self.cfg = load_config()
        self.posts = []
        self.current_audio = ""
        self.audio_source_text = None
        self.busy = False
        self.events = queue.Queue()
        self.voice_items = []
        self._build_ui()
        self._update_initial_status()
        self._load_voices_async()
        self.after(150, self._poll_events)

    def _build_ui(self):
        style = ttk.Style(self)
        try: style.theme_use("clam")
        except Exception: pass
        style.configure("Title.TLabel", font=("Segoe UI", 19, "bold"), foreground="#11243b", background="#edf2f7")
        style.configure("Sub.TLabel", font=("Segoe UI", 9), foreground="#52657a", background="#edf2f7")
        style.configure("Section.TLabelframe.Label", font=("Segoe UI", 10, "bold"), foreground="#17395c")
        style.configure("TButton", font=("Segoe UI", 9), padding=6)
        style.configure("Accent.TButton", font=("Segoe UI", 10, "bold"), padding=8)

        header = ttk.Frame(self, padding=(16, 12, 16, 6))
        header.pack(fill="x")
        ttk.Label(header, text="HoneyVig Wav2Lip Desktop Studio", style="Title.TLabel").pack(anchor="w")
        ttk.Label(header, text="Select a Blogger article or type your own script → create narration → animate the presenter’s lips with Wav2Lip → export MP4 + SRT.", style="Sub.TLabel").pack(anchor="w", pady=(3, 0))
        note = tk.Label(self, text="Wav2Lip open-source release is for personal/research/non-commercial use only. Check the project terms before publishing monetized or client videos.",
                        bg="#fff2d8", fg="#754c00", anchor="w", padx=12, pady=7, font=("Segoe UI", 9, "bold"))
        note.pack(fill="x", padx=16, pady=(4, 8))

        body = ttk.Frame(self, padding=(16, 0, 16, 12))
        body.pack(fill="both", expand=True)
        left = ttk.Frame(body)
        left.pack(side="left", fill="y", padx=(0, 12))
        right = ttk.Frame(body)
        right.pack(side="left", fill="both", expand=True)

        # Blog sources
        blog_box = ttk.LabelFrame(left, text="1. Blog article", padding=10, style="Section.TLabelframe")
        blog_box.pack(fill="x", pady=(0, 10))
        ttk.Label(blog_box, text="Blogger address").pack(anchor="w")
        self.blog_var = tk.StringVar(value=self.cfg["blog_url"])
        ttk.Entry(blog_box, textvariable=self.blog_var, width=43).pack(fill="x", pady=(2, 6))
        ttk.Button(blog_box, text="Fetch latest posts", command=self.fetch_latest).pack(fill="x")
        ttk.Label(blog_box, text="Or load one post URL").pack(anchor="w", pady=(8, 2))
        self.post_url_var = tk.StringVar()
        ttk.Entry(blog_box, textvariable=self.post_url_var, width=43).pack(fill="x")
        ttk.Button(blog_box, text="Load post URL", command=self.load_single_url).pack(fill="x", pady=(5, 8))
        ttk.Label(blog_box, text="Fetched articles").pack(anchor="w")
        self.post_list = tk.Listbox(blog_box, height=9, width=43, exportselection=False, activestyle="dotbox")
        self.post_list.pack(fill="x", pady=(3, 4))
        self.post_list.bind("<<ListboxSelect>>", self.on_post_select)
        ttk.Button(blog_box, text="Use selected article text", command=self.use_selected_post).pack(fill="x")
        ttk.Label(blog_box, text="If feed access fails, paste article text in the editor.", wraplength=285, style="Sub.TLabel").pack(anchor="w", pady=(7, 0))

        # Presenter
        presenter_box = ttk.LabelFrame(left, text="2. Presenter source", padding=10, style="Section.TLabelframe")
        presenter_box.pack(fill="x", pady=(0, 10))
        self.presenter_var = tk.StringVar(value=self.cfg["presenter"])
        ttk.Entry(presenter_box, textvariable=self.presenter_var, width=39).pack(fill="x")
        ttk.Button(presenter_box, text="Choose face image / presenter video", command=self.choose_presenter).pack(fill="x", pady=(5, 4))
        ttk.Label(presenter_box, text="Use a clear, front-facing face with mouth and chin visible. One person only.", wraplength=290, style="Sub.TLabel").pack(anchor="w")

        # Speech
        speech_box = ttk.LabelFrame(left, text="3. Narration voice", padding=10, style="Section.TLabelframe")
        speech_box.pack(fill="x", pady=(0, 10))
        ttk.Label(speech_box, text="Windows voice (choose a male-sounding voice)").pack(anchor="w")
        self.voice_var = tk.StringVar(value=self.cfg.get("voice_name", "Loading Windows voices..."))
        self.voice_combo = ttk.Combobox(speech_box, textvariable=self.voice_var, state="readonly", width=39, values=["Loading Windows voices..."])
        self.voice_combo.pack(fill="x", pady=(2, 5))
        ttk.Label(speech_box, text="Speaking rate").pack(anchor="w")
        self.rate_var = tk.IntVar(value=int(self.cfg.get("voice_rate", 165)))
        ttk.Scale(speech_box, from_=115, to=220, variable=self.rate_var, orient="horizontal").pack(fill="x")
        ttk.Button(speech_box, text="Generate narration WAV", command=self.generate_audio).pack(fill="x", pady=(7, 4))
        ttk.Button(speech_box, text="Use an existing MP3 / WAV", command=self.choose_audio).pack(fill="x")
        self.audio_status = ttk.Label(speech_box, text="No narration audio selected.", wraplength=290, style="Sub.TLabel")
        self.audio_status.pack(anchor="w", pady=(6, 0))

        # Model settings
        cfg_box = ttk.LabelFrame(left, text="4. Wav2Lip / FFmpeg setup", padding=10, style="Section.TLabelframe")
        cfg_box.pack(fill="x", pady=(0, 10))
        self.repo_var = tk.StringVar(value=self.cfg["wav2lip_repo"])
        self.py_var = tk.StringVar(value=self.cfg["wav2lip_python"])
        self.ckpt_var = tk.StringVar(value=self.cfg["wav2lip_checkpoint"])
        self.sfd_var = tk.StringVar(value=self.cfg["sfd_checkpoint"])
        self.ffmpeg_var = tk.StringVar(value=self.cfg.get("ffmpeg", ""))
        self._path_row(cfg_box, "Wav2Lip repo", self.repo_var, self.browse_repo)
        self._path_row(cfg_box, "Wav2Lip Python", self.py_var, self.browse_python)
        self._path_row(cfg_box, "Model checkpoint", self.ckpt_var, self.browse_checkpoint)
        self._path_row(cfg_box, "SFD detector", self.sfd_var, self.browse_sfd)
        self._path_row(cfg_box, "FFmpeg exe (optional)", self.ffmpeg_var, self.browse_ffmpeg)
        ttk.Button(cfg_box, text="Save paths", command=self.save_paths).pack(fill="x", pady=(6, 0))
        ttk.Button(cfg_box, text="Check Wav2Lip setup", command=self.check_wav2lip_setup).pack(fill="x", pady=(5, 0))

        # Right editor area
        editor_box = ttk.LabelFrame(right, text="5. Narration script editor", padding=10, style="Section.TLabelframe")
        editor_box.pack(fill="both", expand=True)
        title_row = ttk.Frame(editor_box)
        title_row.pack(fill="x", pady=(0, 6))
        ttk.Label(title_row, text="Video title").pack(side="left")
        self.title_var = tk.StringVar(value="HoneyVig Tutorial")
        ttk.Entry(title_row, textvariable=self.title_var).pack(side="left", fill="x", expand=True, padx=(8, 0))
        self.script = tk.Text(editor_box, wrap="word", font=("Segoe UI", 10), undo=True, height=23, padx=9, pady=8)
        scroll = ttk.Scrollbar(editor_box, orient="vertical", command=self.script.yview)
        self.script.configure(yscrollcommand=scroll.set)
        self.script.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.script.insert("1.0", "Load an article from the Blogger panel or type/paste your narration here.\n\nEdit the text before creating speech.")
        lower = ttk.Frame(editor_box)
        lower.pack(fill="x", pady=(8, 0))
        self.word_label = ttk.Label(lower, text="0 words · SRT timings are estimated from word count", style="Sub.TLabel")
        self.word_label.pack(side="left")
        ttk.Button(lower, text="Clear text", command=lambda: self.script.delete("1.0", "end")).pack(side="right")
        self.script.bind("<KeyRelease>", self.update_word_count)

        output_row = ttk.LabelFrame(right, text="6. Create actual lip-synced video", padding=10, style="Section.TLabelframe")
        output_row.pack(fill="x", pady=(10, 0))
        dest_row = ttk.Frame(output_row); dest_row.pack(fill="x")
        ttk.Label(dest_row, text="Save MP4 to").pack(side="left")
        self.output_var = tk.StringVar(value=self.cfg.get("output_dir", r"C:\HoneyVig_TalkingVideos"))
        ttk.Entry(dest_row, textvariable=self.output_var).pack(side="left", fill="x", expand=True, padx=8)
        ttk.Button(dest_row, text="Browse", command=self.browse_output).pack(side="right")
        self.pads_var = tk.IntVar(value=int(self.cfg.get("pads_bottom", 20)))
        self.resize_var = tk.IntVar(value=int(self.cfg.get("resize_factor", 1)))
        opts = ttk.Frame(output_row); opts.pack(fill="x", pady=(7, 2))
        ttk.Label(opts, text="Extra bottom face padding").pack(side="left")
        ttk.Spinbox(opts, from_=0, to=80, textvariable=self.pads_var, width=5).pack(side="left", padx=(5, 18))
        ttk.Label(opts, text="Resize source video").pack(side="left")
        ttk.Combobox(opts, textvariable=self.resize_var, values=[1, 2, 3], width=4, state="readonly").pack(side="left", padx=5)
        self.build_button = ttk.Button(output_row, text="GENERATE WAV2LIP MP4 + SRT", style="Accent.TButton", command=self.build_video)
        self.build_button.pack(fill="x", pady=(7, 4))
        self.open_button = ttk.Button(output_row, text="Open output folder", command=self.open_output_folder)
        self.open_button.pack(fill="x")
        self.status_var = tk.StringVar(value="Ready. Install Wav2Lip and add its model checkpoint before rendering.")
        ttk.Label(right, textvariable=self.status_var, wraplength=770, style="Sub.TLabel").pack(anchor="w", pady=(8, 0))

        log_box = ttk.LabelFrame(right, text="Activity log", padding=8, style="Section.TLabelframe")
        log_box.pack(fill="both", expand=False, pady=(10, 0))
        self.log = tk.Text(log_box, height=7, wrap="word", state="disabled", font=("Consolas", 9))
        self.log.pack(fill="both", expand=True)
        self._append_log("Studio opened. Wav2Lip needs a local model checkpoint before the lip-sync button can work.")

    def _update_initial_status(self):
        repo_ok = Path(self.cfg.get("wav2lip_repo", "")) / "inference.py"
        checkpoint_ok = Path(self.cfg.get("wav2lip_checkpoint", ""))
        py_ok = Path(self.cfg.get("wav2lip_python", ""))
        if repo_ok.is_file() and checkpoint_ok.is_file() and py_ok.is_file():
            self.status_var.set("Wav2Lip files appear present. Click Check Wav2Lip setup to verify imports and FFmpeg before rendering.")
        else:
            self.status_var.set("Setup required: run install_wav2lip_c_drive.bat, then download the Wav2Lip checkpoint. The desktop editor can be used before setup.")

    def check_wav2lip_setup(self):
        repo = Path(self.repo_var.get().strip())
        py = Path(self.py_var.get().strip())
        ckpt = Path(self.ckpt_var.get().strip())
        sfd = Path(self.sfd_var.get().strip())
        ffmpeg_cfg = self.ffmpeg_var.get().strip()
        def work(log):
            missing = []
            for label, path in [("Wav2Lip inference.py", repo / "inference.py"),
                                ("Wav2Lip Python", py), ("Wav2Lip checkpoint", ckpt),
                                ("SFD face detector checkpoint", sfd)]:
                if not path.is_file(): missing.append(f"{label}: {path}")
            if missing:
                raise RuntimeError("Wav2Lip setup is incomplete:\n\n" + "\n".join(missing) + "\n\nRun install_wav2lip_c_drive.bat and follow CHECKPOINT_DOWNLOAD_GUIDE.txt.")
            log("Checking Wav2Lip Python imports and model runtime...")
            cmd = [str(py), "-c", "import torch,cv2,librosa,numpy; print('torch',torch.__version__,'CUDA',torch.cuda.is_available()); print('opencv',cv2.__version__); print('librosa',librosa.__version__)"]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
            if result.returncode:
                raise RuntimeError("Wav2Lip Python environment import test failed:\n" + (result.stderr or result.stdout)[-3000:])
            from media_tools import find_exe
            ff = find_exe("ffmpeg", ffmpeg_cfg)
            fp = find_exe("ffprobe", str(Path(ff).with_name("ffprobe.exe")) if Path(ff).suffix.lower()==".exe" and Path(ff).with_name("ffprobe.exe").exists() else "")
            return result.stdout.strip() + f"\nFFmpeg: {ff}\nFFprobe: {fp}"
        def complete(result):
            self._append_log("Wav2Lip setup check passed:\n" + result)
            self.status_var.set("Wav2Lip, checkpoint, face detector, Python modules and FFmpeg are present. Ready to render.")
            messagebox.showinfo("Wav2Lip setup verified", result)
        self._start_task("Checking Wav2Lip environment...", work, complete)

    def _path_row(self, parent, label, variable, command):
        row = ttk.Frame(parent); row.pack(fill="x", pady=2)
        ttk.Label(row, text=label, width=17).pack(side="left")
        ttk.Entry(row, textvariable=variable, width=30).pack(side="left", fill="x", expand=True)
        ttk.Button(row, text="...", width=3, command=command).pack(side="right", padx=(4, 0))

    def _load_voices_async(self):
        def worker():
            try:
                voices = list_voices()
                self.events.put(("voices", voices))
            except Exception as exc:
                self.events.put(("log", f"Could not load Windows voices: {exc}"))
        threading.Thread(target=worker, daemon=True).start()

    def _poll_events(self):
        try:
            while True:
                kind, payload = self.events.get_nowait()
                if kind == "log": self._append_log(str(payload))
                elif kind == "status": self.status_var.set(str(payload))
                elif kind == "voices":
                    self.voice_items = payload
                    labels = [f"{v['name']}  [{v['index']}]" for v in payload]
                    self.voice_combo["values"] = labels or ["No SAPI voices found"]
                    saved_id = self.cfg.get("voice_id", "")
                    match = next((i for i, v in enumerate(payload) if v["id"] == saved_id), 0)
                    if payload: self.voice_combo.current(match)
                elif kind == "done":
                    self.busy = False
                    self.build_button.configure(state="normal")
                    callback, result, error = payload
                    if error:
                        self._append_log("ERROR: " + str(error))
                        self.status_var.set("Task failed. See Activity log for details.")
                        messagebox.showerror("HoneyVig Studio", str(error))
                    else:
                        try: callback(result)
                        except Exception as exc:
                            self._append_log("Completion handler error: " + str(exc))
                            messagebox.showerror("HoneyVig Studio", str(exc))
        except queue.Empty:
            pass
        self.after(150, self._poll_events)

    def _append_log(self, text):
        self.log.configure(state="normal")
        self.log.insert("end", f"[{time.strftime('%H:%M:%S')}] {text}\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def _start_task(self, label, work, complete):
        if self.busy: return
        self.busy = True
        self.build_button.configure(state="disabled")
        self.status_var.set(label)
        self._append_log(label)
        def runner():
            try:
                result = work(lambda msg: self.events.put(("log", msg)))
                self.events.put(("done", (complete, result, None)))
            except Exception as exc:
                self.events.put(("done", (complete, None, str(exc))))
        threading.Thread(target=runner, daemon=True).start()

    def fetch_latest(self):
        blog = self.blog_var.get().strip()
        def work(log):
            log("Requesting Blogger posts feed...")
            rows = fetch_posts(blog, 100)
            if not rows: raise RuntimeError("No posts were returned. Check the URL or paste a direct article URL.")
            return rows
        def complete(rows):
            self.posts = rows
            self.post_list.delete(0, "end")
            for p in rows:
                date = (p.get("published", "")[:10])
                self.post_list.insert("end", f"{p['title']}  |  {date}")
            self.status_var.set(f"Loaded {len(rows)} Blogger posts. Select one and click Use selected article text.")
            self._append_log(f"Loaded {len(rows)} posts from {blog}.")
        self._start_task("Fetching Blogger posts...", work, complete)

    def on_post_select(self, _event=None):
        try:
            idx = self.post_list.curselection()[0]
            self.title_var.set(self.posts[idx].get("title", "HoneyVig Tutorial"))
        except Exception: pass

    def use_selected_post(self):
        try: idx = self.post_list.curselection()[0]
        except Exception:
            messagebox.showinfo("Select an article", "Choose an article in the fetched list first."); return
        post = self.posts[idx]
        self.title_var.set(post.get("title", "HoneyVig Tutorial"))
        self.script.delete("1.0", "end")
        self.script.insert("1.0", post.get("text", ""))
        self.update_word_count()
        self._append_log(f"Loaded article text: {post.get('title', '')}")

    def load_single_url(self):
        url = self.post_url_var.get().strip()
        def work(log):
            log("Loading the article URL...")
            return fetch_post_url(url)
        def complete(post):
            self.title_var.set(post["title"])
            self.script.delete("1.0", "end"); self.script.insert("1.0", post["text"])
            self.update_word_count()
            self._append_log("Loaded article: " + post["title"])
            self.status_var.set("Article loaded. Review/edit its text, then generate narration.")
        self._start_task("Loading Blogger article URL...", work, complete)

    def choose_presenter(self):
        path = filedialog.askopenfilename(title="Choose presenter image or video", filetypes=[("Face image or video", "*.jpg *.jpeg *.png *.webp *.bmp *.mp4 *.mov *.mkv *.avi *.webm *.m4v"), ("All files", "*.*")])
        if path:
            self.presenter_var.set(path); self.cfg["presenter"] = path; save_config(self.cfg)
            self._append_log("Presenter selected: " + path)

    def choose_audio(self):
        path = filedialog.askopenfilename(title="Choose narration audio", filetypes=[("Audio", "*.wav *.mp3 *.m4a *.aac *.flac"), ("All files", "*.*")])
        if path:
            self.current_audio = path
            self.audio_source_text = None
            self.audio_status.configure(text="Selected: " + path)
            self._append_log("Narration file selected: " + path)

    def generate_audio(self):
        text = self.script.get("1.0", "end-1c").strip()
        if not text:
            messagebox.showwarning("Missing text", "Load a blog post or type narration first."); return
        voice = None
        try:
            idx = self.voice_combo.current()
            if idx >= 0 and idx < len(self.voice_items): voice = self.voice_items[idx]
        except Exception: pass
        voice_id = voice["id"] if voice else ""
        voice_name = voice["name"] if voice else "Windows default voice"
        rate = int(self.rate_var.get())
        out_dir = Path(self.cfg.get("work_dir", DEFAULTS["work_dir"]))
        # Keep all staging path names simple; Wav2Lip's upstream inference uses FFmpeg shell commands internally.
        out_dir.mkdir(parents=True, exist_ok=True)
        audio_out = out_dir / "narration_source.wav"
        def work(log):
            log(f"Generating Windows speech using {voice_name} at rate {rate}...")
            return synthesize(text, str(audio_out), voice_id=voice_id, rate=rate)
        def complete(result):
            self.current_audio = result
            self.audio_source_text = text
            self.audio_status.configure(text="Generated: " + result)
            self.cfg["voice_id"] = voice_id or ""; self.cfg["voice_name"] = voice_name; self.cfg["voice_rate"] = rate
            save_config(self.cfg)
            self._append_log("Narration WAV created: " + result)
            self.status_var.set("Narration audio is ready. Choose or confirm your presenter, then generate the lip-synced video.")
        self._start_task("Generating speech audio...", work, complete)

    def save_paths(self):
        self.cfg.update(wav2lip_repo=self.repo_var.get().strip(), wav2lip_python=self.py_var.get().strip(),
                        wav2lip_checkpoint=self.ckpt_var.get().strip(), sfd_checkpoint=self.sfd_var.get().strip(),
                        ffmpeg=self.ffmpeg_var.get().strip(), work_dir=self.cfg.get("work_dir", DEFAULTS["work_dir"]),
                        output_dir=self.output_var.get().strip(), pads_bottom=int(self.pads_var.get()), resize_factor=int(self.resize_var.get()))
        save_config(self.cfg)
        self._append_log("Settings saved to config.json.")
        messagebox.showinfo("Settings saved", "Wav2Lip and output paths saved.")

    def _browse(self, variable, title, filetypes=None, directory=False):
        if directory:
            path = filedialog.askdirectory(title=title, initialdir=variable.get() if Path(variable.get()).exists() else None)
        else:
            path = filedialog.askopenfilename(title=title, filetypes=filetypes or [("All files", "*.*")])
        if path: variable.set(path)
    def browse_repo(self): self._browse(self.repo_var, "Select C:\\Wav2Lip\\repo", directory=True)
    def browse_python(self): self._browse(self.py_var, "Select Wav2Lip venv python.exe", [("Python executable", "python.exe"), ("All files", "*.*")])
    def browse_checkpoint(self): self._browse(self.ckpt_var, "Select Wav2Lip model checkpoint", [("PyTorch checkpoint", "*.pth *.pt"), ("All files", "*.*")])
    def browse_sfd(self): self._browse(self.sfd_var, "Select SFD face detector checkpoint", [("PyTorch checkpoint", "*.pth"), ("All files", "*.*")])
    def browse_ffmpeg(self): self._browse(self.ffmpeg_var, "Select ffmpeg.exe", [("FFmpeg executable", "ffmpeg.exe"), ("All files", "*.*")])
    def browse_output(self): self._browse(self.output_var, "Select video output folder", directory=True)
    def open_output_folder(self):
        folder = Path(self.output_var.get())
        folder.mkdir(parents=True, exist_ok=True)
        if os.name == "nt": os.startfile(str(folder))
        else: subprocess.Popen(["xdg-open", str(folder)])

    def update_word_count(self, _event=None):
        text = self.script.get("1.0", "end-1c")
        self.word_label.configure(text=f"{len(text.split())} words · {len(text)} characters")

    def build_video(self):
        text = self.script.get("1.0", "end-1c").strip()
        if not text:
            messagebox.showwarning("No narration", "Load an article or type text first."); return
        if not self.current_audio or not Path(self.current_audio).is_file():
            messagebox.showwarning("No audio", "First generate narration WAV or choose an existing audio file."); return
        if self.audio_source_text is not None and self.audio_source_text != text:
            messagebox.showwarning("Narration is out of date", "You edited the script after creating the voice. Generate narration again so the mouth animation and subtitles match the current text.")
            return
        presenter = self.presenter_var.get().strip()
        if not presenter or not Path(presenter).is_file():
            messagebox.showwarning("No presenter", "Choose a presenter face image or video first."); return
        self.save_paths_silent()
        title = self.title_var.get().strip() or "HoneyVig Tutorial"
        out_dir = Path(self.output_var.get().strip() or DEFAULTS["output_dir"])
        out_dir.mkdir(parents=True, exist_ok=True)
        output = out_dir / f"{safe_name(title)}_lipsynced.mp4"
        cfg = self.cfg.copy()
        def work(log):
            return run_wav2lip(repo_dir=cfg["wav2lip_repo"], python_exe=cfg["wav2lip_python"],
                checkpoint=cfg["wav2lip_checkpoint"], sfd_checkpoint=cfg["sfd_checkpoint"],
                ffmpeg_path=cfg.get("ffmpeg", ""), presenter_path=presenter, audio_path=self.current_audio,
                narration_text=text, output_path=str(output), work_dir=cfg.get("work_dir", DEFAULTS["work_dir"]),
                pads_bottom=int(self.pads_var.get()), resize_factor=int(self.resize_var.get()), progress=log)
        def complete(path):
            self.status_var.set("Lip-synced MP4 and subtitle track created successfully.")
            self._append_log("VIDEO READY: " + path)
            messagebox.showinfo("Video completed", "Wav2Lip video created successfully:\n\n" + path)
            if os.name == "nt": os.startfile(str(Path(path).parent))
        self._start_task("Preparing Wav2Lip video...", work, complete)

    def save_paths_silent(self):
        self.cfg.update(blog_url=self.blog_var.get().strip(), wav2lip_repo=self.repo_var.get().strip(),
            wav2lip_python=self.py_var.get().strip(), wav2lip_checkpoint=self.ckpt_var.get().strip(),
            sfd_checkpoint=self.sfd_var.get().strip(), ffmpeg=self.ffmpeg_var.get().strip(),
            output_dir=self.output_var.get().strip(), pads_bottom=int(self.pads_var.get()), resize_factor=int(self.resize_var.get()))
        save_config(self.cfg)


if __name__ == "__main__":
    app = HoneyVigStudio()
    app.mainloop()
