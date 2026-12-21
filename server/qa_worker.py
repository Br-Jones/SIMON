"""Persistent local cross-encoder and SQuAD2 question answering worker.
JSON lines over stdin/stdout; no HTTP listener or runtime downloads.
"""
import os,sys,json
os.environ["HF_HUB_DISABLE_TELEMETRY"]="1"
SETUP="--setup" in sys.argv
if not SETUP:
    os.environ["HF_HUB_OFFLINE"]="1"
    os.environ["TRANSFORMERS_OFFLINE"]="1"
from sentence_transformers import CrossEncoder
from transformers import AutoTokenizer,AutoModelForQuestionAnswering,pipeline
DEVICE=os.getenv("SIMON_RETRIEVAL_DEVICE","cpu")
RERANK="cross-encoder/ms-marco-MiniLM-L6-v2"
QA="deepset/minilm-uncased-squad2"
ranker=CrossEncoder(RERANK,device=DEVICE,local_files_only=not SETUP,trust_remote_code=False)
tokenizer=AutoTokenizer.from_pretrained(QA,local_files_only=not SETUP,trust_remote_code=False)
model=AutoModelForQuestionAnswering.from_pretrained(QA,local_files_only=not SETUP,trust_remote_code=False)
reader=pipeline("question-answering",model=model,tokenizer=tokenizer,device=DEVICE)
def process(req):
    q=req["question"];texts=req["texts"][:32]
    if req["action"]=="rerank":
        return ranker.predict([(q,t) for t in texts],show_progress_bar=False).tolist()
    if req["action"]=="qa":
        return [reader(question=q,context=t,handle_impossible_answer=True,max_answer_len=48) for t in texts]
    raise ValueError("Unknown action")
if SETUP:
    text="The fictional city of Luma has a population of 42 people."
    print(process({"action":"rerank","question":"What is Luma's population?","texts":[text]}))
    result=process({"action":"qa","question":"What is Luma's population?","texts":[text]})
    print(result)
    if not result or "42" not in result[0]["answer"]:raise RuntimeError("QA smoke test failed")
else:
    for line in sys.stdin:
        try:
            req=json.loads(line)
            print(json.dumps({"ok":True,"result":process(req)}),flush=True)
        except Exception as exc:
            print(json.dumps({"ok":False,"error":type(exc).__name__+": "+str(exc)[:160]}),flush=True)
