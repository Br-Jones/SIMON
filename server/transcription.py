"""Local WAV transcription using optional whisper.cpp CLI; no external audio API."""
import os, subprocess, tempfile, wave, io, threading
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
LOCK=threading.Lock()
def paths():
    return Path(os.getenv("SIMON_WHISPER_EXE",str(ROOT/"voice"/"whisper"/"whisper-cli.exe"))),Path(os.getenv("SIMON_WHISPER_MODEL",str(ROOT/"voice"/"models"/"ggml-base.en.bin")))
def available():
    exe,model=paths();return exe.is_file() and model.is_file()
def validate_wav(data):
    if len(data)>1000000:raise ValueError("Recording too large")
    with wave.open(io.BytesIO(data)) as w:
        if w.getnchannels()!=1 or w.getsampwidth()!=2 or w.getframerate()!=16000 or not 0<w.getnframes()<=480000:raise ValueError("Expected mono 16 kHz PCM, maximum 30 seconds")
def transcribe(data):
    validate_wav(data)
    if not available():raise RuntimeError("Install local whisper.cpp and model")
    exe,model=paths()
    with LOCK,tempfile.TemporaryDirectory() as td:
        inp=Path(td)/"audio.wav";inp.write_bytes(data)
        out=Path(td)/"transcript"
        subprocess.run([str(exe.resolve()),"-m",str(model.resolve()),"-f",str(inp),"-l","en","-nt","-otxt","-of",str(out)],capture_output=True,check=True,timeout=90)
        return Path(str(out)+".txt").read_text(encoding="utf-8").strip()[:1000]
