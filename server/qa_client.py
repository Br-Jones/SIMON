"""Bounded persistent subprocess client. Fail closed to non-neural retrieval."""
import os,json,subprocess,threading,queue,time,math
from pathlib import Path
LOCK=threading.Lock()
PROC=None
OUTPUT=None
RETRY=0
def _read(proc,out):
    try:
        for line in proc.stdout:out.put(line)
    finally:out.put(None)
def _stop():
    global PROC,OUTPUT
    if PROC:
        try:PROC.kill();PROC.wait(timeout=2)
        except Exception:pass
    PROC=None;OUTPUT=None
def status():
    return {"configured":bool(os.getenv("SIMON_RETRIEVAL_PYTHON")),"running":PROC is not None and PROC.poll() is None,"cooldown":max(0,round(RETRY-time.monotonic()))}
def infer(action,q,texts,trace=lambda *a:None):
    global PROC,OUTPUT,RETRY
    exe=os.getenv("SIMON_RETRIEVAL_PYTHON","")
    if not exe:
        trace("qa_disabled","local","Set SIMON_RETRIEVAL_PYTHON after setup")
        return None
    with LOCK:
        if time.monotonic()<RETRY:return None
        try:
            if PROC is None or PROC.poll() is not None:
                _stop()
                PROC=subprocess.Popen([exe,"-u",str(Path(__file__).with_name("qa_worker.py"))],
                    stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                    text=True,encoding="utf-8",env={**os.environ,"HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1"})
                OUTPUT=queue.Queue()
                threading.Thread(target=_read,args=(PROC,OUTPUT),daemon=True).start()
            PROC.stdin.write(json.dumps({"action":action,"question":q,"texts":texts})+"\n");PROC.stdin.flush()
            line=OUTPUT.get(timeout=45)
            if line is None:raise RuntimeError("Worker exited")
            obj=json.loads(line)
            if not obj.get("ok"):raise RuntimeError(obj.get("error","Worker failed"))
            values=obj["result"]
            if not isinstance(values,list) or len(values)!=len(texts):raise ValueError("Invalid worker result")
            if action=="rerank" and not all(isinstance(v,(int,float)) and math.isfinite(v) for v in values):raise ValueError("Invalid ranking scores")
            trace("qa_worker",action,str(len(values))+" results")
            return values
        except Exception as exc:
            _stop();RETRY=time.monotonic()+60
            trace("qa_fallback",action,type(exc).__name__+": "+str(exc)[:120])
            return None
