"""Local speech synthesis. No network requests or shell execution."""
import os, subprocess, tempfile, wave, io, threading
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
LOCK=threading.Lock()
VOICES={"piper":"Local neural voice (Piper)","windows":"Windows installed voice"}
def piper_files():
    return (Path(os.getenv("SIMON_PIPER_EXE",str(ROOT/"voice"/"piper"/"piper.exe"))),
            Path(os.getenv("SIMON_PIPER_MODEL",str(ROOT/"voice"/"models"/"en_GB-alan-medium.onnx"))))
def available():
    exe,model=piper_files()
    return {"piper":exe.is_file() and model.is_file() and Path(str(model)+".json").is_file(),"windows":os.name=="nt"}
def synthesize(text,engine="auto"):
    if engine=="auto": engine="piper" if available()["piper"] else "windows"
    if not available().get(engine): raise RuntimeError("Voice engine not installed")
    with LOCK,tempfile.TemporaryDirectory() as td:
        out=Path(td)/"speech.wav"
        if engine=="piper":
            exe,model=piper_files()
            subprocess.run([str(exe),"-m",str(model),"-f",str(out)],input=text.encode("utf-8"),capture_output=True,check=True,timeout=60)
        else:
            # Fixed script; text and output path are passed as data, never code.
            script=Path(td)/"voice.ps1"
            script.write_text("Add-Type -AssemblyName System.Speech\n$s=New-Object System.Speech.Synthesis.SpeechSynthesizer\ntry { $s.SetOutputToWaveFile($env:SIMON_WAV); $s.Speak([IO.File]::ReadAllText($env:SIMON_TEXT)) } finally { $s.Dispose() }\n",encoding="utf-8")
            inp=Path(td)/"input.txt";inp.write_text(text,encoding="utf-8")
            subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass","-File",str(script)],env={**os.environ,"SIMON_WAV":str(out),"SIMON_TEXT":str(inp)},capture_output=True,check=True,timeout=60)
        data=out.read_bytes()
        with wave.open(io.BytesIO(data)) as w:
            if not w.getnframes(): raise RuntimeError("Empty speech")
        return data
