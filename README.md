# HoneyVig Wav2Lip Desktop Studio V2

A local Windows desktop application for turning a HoneyVig Blogger post or typed text into a spoken presenter video with **actual generated mouth movement** using the Wav2Lip inference program and FFmpeg.

## What it does

1. Fetches the latest public posts from `https://honeyvig.blogspot.com/` through the Blogger JSON feed.
2. Loads an individual Blogger post URL, or accepts text typed/pasted into the desktop editor.
3. Lets you edit the narration before generating speech.
4. Uses a selected Windows SAPI voice through `pyttsx3`, or accepts an existing WAV/MP3/M4A narration recording.
5. Uses a still face image or a presenter video as the face source. The supplied image is a fictional AI-generated male presenter.
6. Normalizes the narration to mono, 16 kHz WAV for Wav2Lip.
7. Runs Wav2Lip inference with the local checkpoint and face-detection checkpoint.
8. Uses FFmpeg to add a selectable SRT subtitle track and produce the final MP4.
9. Saves final videos in `C:\HoneyVig_TalkingVideos` by default.

The app is a desktop Tkinter application. It is not Streamlit. The video is rendered offline after narration is generated; this is not a live webcam broadcasting system.

## Important Wav2Lip rights restriction

**Read this before using the model.** The upstream Wav2Lip README states that its open-source code and checkpoint may only be used for personal, research and non-commercial purposes. It says commercial use is prohibited and asks commercial users to contact the rights holders. This matters if your blog is monetized, the video promotes a paid service, or the video is made for a client. Obtain written commercial permission or use a commercially licensed alternative before such use.

Upstream terms and project:
- https://github.com/Rudrabha/Wav2Lip
- https://github.com/Rudrabha/Wav2Lip#non-commercial-open-source-version

This package does not include the Wav2Lip source repository or its pretrained model checkpoint. The installer downloads the upstream source and face detector from their published locations; the main Wav2Lip speech checkpoint must be obtained manually from the official upstream link. The user is responsible for complying with the model terms.

Also use only a face image/video and voice that you own or have permission to use. Do not impersonate someone or imply that a synthetic presenter is a real person.

## Recommended Windows install

Your existing Python 3.15 is not the runtime used for Wav2Lip. This package deliberately creates a separate Python 3.12 virtual environment to avoid the older ML stack conflicting with your existing Python installation.

### Step 1 — Extract to C:

Extract the ZIP to:

```text
C:\HoneyVig_Wav2Lip_Desktop_Studio_V2
```

### Step 2 — Install Python 3.12.10 x64 if needed

The installer checks for `py -3.12` and first tries the Python Install Manager command `py install 3.12` to install the current Python 3.12 patch. If that manager is unavailable, install the Windows Python 3.12.10 x64 full installer from:

https://www.python.org/downloads/release/python-31210/

Enable the Python Launcher during installation. Rebooting is usually not necessary, but open a new Command Prompt after installation.

### Step 3 — Install Wav2Lip under C:\Wav2Lip

Double-click:

```text
install_wav2lip_c_drive.bat
```

It will:
- download the official Wav2Lip source into `C:\Wav2Lip\repo`;
- create a dedicated Python environment at `C:\Wav2Lip\.venv`;
- install a Python 3.12-compatible CPU PyTorch stack and inference dependencies;
- download the SFD face detector checkpoint to the official expected path;
- create `C:\Wav2Lip\work` and `C:\HoneyVig_TalkingVideos`.

CPU PyTorch is installed by default for broad compatibility. Inference will work more slowly on CPU. This installer does not install NVIDIA CUDA or GPU drivers.

### Step 4 — Download the Wav2Lip speech checkpoint manually

The main Wav2Lip checkpoint is a separate model file and is not included in this ZIP. See:

```text
CHECKPOINT_DOWNLOAD_GUIDE.txt
```

Download the Wav2Lip + GAN checkpoint from the official upstream checkpoint page and save it as:

```text
C:\Wav2Lip\checkpoints\wav2lip_gan.pth
```

If you use a differently named checkpoint, select it in the app using **Model checkpoint → Browse**.

### Step 5 — Launch the desktop app

Double-click:

```text
RUN_STUDIO.bat
```

It uses `C:\Wav2Lip\.venv\Scripts\python.exe` when present. That environment contains the desktop app dependencies too.

## How to make a talking presenter video

1. Click **Fetch latest posts** to retrieve HoneyVig posts.
2. Select an article and click **Use selected article text**. Or paste/type your own narration directly in the large editor.
3. Review the text. Remove menus, cookie notices, navigation labels and any text you do not want spoken.
4. Choose a face image or presenter video. A clear, single, front-facing face works best. For a still image, Wav2Lip animates the mouth while the rest of the image remains still.
5. Select a Windows voice and speaking rate; click **Generate narration WAV**. Alternatively, select your own MP3/WAV recording.
6. Confirm the Wav2Lip repo, Python, speech checkpoint and SFD checkpoint paths. The defaults match the installer locations.
7. Click **GENERATE WAV2LIP MP4 + SRT**.
8. The final video and SRT are written to `C:\HoneyVig_TalkingVideos`.

## Face source quality tips

- Use one visible person only.
- Face camera directly, with mouth and chin clearly visible.
- Avoid hands, microphones, masks, text or other objects covering the mouth.
- Use even lighting and a reasonably high-resolution face.
- A portrait photo should show the whole lower face; the app converts it to a normalized JPG before inference.
- For a source video, use stable framing and a clear face. The source clip provides body/head motion; Wav2Lip generates the mouth region.

## Output files

Default folders:

```text
C:\Wav2Lip\repo                  # downloaded Wav2Lip source
C:\Wav2Lip\.venv                 # separate Python 3.12 environment
C:\Wav2Lip\checkpoints           # manually downloaded Wav2Lip model
C:\Wav2Lip\work                  # staging audio, face and raw render
C:\HoneyVig_TalkingVideos        # final MP4 and captions
```

The final MP4 contains an embedded selectable subtitle track (`mov_text`). A sidecar `.srt` file is saved beside the MP4. Subtitle cue timing is estimated from the narration text and total audio length, not generated by word-level speech recognition. The output is H.264/AAC MP4, suitable for playback and further editing.

## FFmpeg

The installer checks that FFmpeg can be found from PATH during inference. If it is not available, install an FFmpeg Windows build and add its `bin` folder to PATH, or browse to `ffmpeg.exe` in the app settings. `ffprobe.exe` should be in the same `bin` directory.

## Troubleshooting

- **Python 3.12 not found:** install the x64 Python 3.12.10 release linked above and enable the Python Launcher, then rerun the installer.
- **`inference.py` missing:** rerun `install_wav2lip_c_drive.bat` while connected to the internet.
- **Checkpoint missing:** follow `CHECKPOINT_DOWNLOAD_GUIDE.txt`; the large Wav2Lip checkpoint is intentionally not bundled.
- **SFD checkpoint missing:** rerun the installer; check `C:\Wav2Lip\repo\face_detection\detection\sfd\s3fd.pth`.
- **Face not detected:** choose a frontal, well-lit, single-person image/video. Try a video with less head rotation or higher face resolution.
- **FFmpeg not found:** install it and put its `bin` directory on PATH, or set the full `ffmpeg.exe` path in the app settings.
- **Out of memory:** reduce the source video resolution, choose resize factor 2, close other GPU-heavy programs, or run with CPU. CPU mode is slower.
- **TTS failed:** install/enable a Windows speech voice, or use **Use an existing MP3 / WAV**.
- **Blogger feed unavailable:** paste a direct Blogger post URL or paste the article text manually.
- **Python 3.15 PATH warnings:** unrelated; the dedicated Wav2Lip environment is installed under `C:\Wav2Lip\.venv`.

## Verification status

This project has been syntax-checked and its text cleanup, subtitle timing and image-staging helpers have been tested in the build environment. The build environment does not have the user's Windows Python 3.12 setup, Wav2Lip checkpoint, Windows SAPI voice or personal face media; therefore actual Wav2Lip inference on your PC is not claimed as tested. The installer performs a module verification after installation, and you must supply the speech checkpoint before the first render. The application uses the Python 3.12 series because the pinned PyTorch 2.2.2 wheel supports CPython 3.12 on Windows. The installer prefers the current 3.12 patch through Python Install Manager; the 3.12.10 page is the fallback full Windows installer page.
