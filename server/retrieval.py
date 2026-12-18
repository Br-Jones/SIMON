"""Contextual passage search: BM25, optional local embeddings and cross-encoder."""
import math,re,os,sys,json,subprocess
from pathlib import Path
from collections import Counter
from .knowledge import terms

def chunks(body,words=90,overlap=28):
    sentences=re.split(r"\n+|(?<!\b[A-Z])(?<=[.!?])\s+(?=[A-Z])",body[:50000])
    units=[]
    for s in sentences:
        s=" ".join(s.split())
        if not s or re.match(r"^(?:skip to|cookie settings|subscribe|sign in|suggested searches|share this|related articles)\b",s,re.I):continue
        w=s.split()
        units.extend(" ".join(w[i:i+words]) for i in range(0,len(w),words))
    result=[];i=0
    while i<len(units):
        j=i;length=0
        while j<len(units) and (j==i or length+len(units[j].split())<=words):
            length+=len(units[j].split());j+=1
        result.append(" ".join(units[i:j]))
        if j==len(units):break
        k=j;tail=0
        while k>i+1 and tail<overlap:
            k-=1;tail+=len(units[k].split())
        i=max(i+1,k)
    return list(dict.fromkeys(result))

def tokens(s):return re.findall(r"[a-z0-9]+",s.lower())

def bm25(q,texts):
    counts=[Counter(tokens(t)) for t in texts]
    n=len(counts);avg=sum(sum(c.values()) for c in counts)/max(n,1) or 1
    query=set(terms(q))
    # Query expansion uses generic measurement/relationship vocabulary, not known answers.
    if re.search(r"\b(?:how tall|height)\b",q,re.I):query.update(("height","elevation","meters","metres","high"))
    if re.search(r"\b(?:how far|distance)\b",q,re.I):query.update(("distance","average","miles","kilometers","kilometres"))
    if re.search(r"\b(?:how many|count)\b",q,re.I):query.update(("number","total","count"))
    df={t:sum(t in c for c in counts) for t in query}
    scores=[]
    for c in counts:
        length=sum(c.values());score=0
        for t in query:
            f=c[t]
            if f:score+=math.log(1+(n-df[t]+.5)/(df[t]+.5))*f*2.2/(f+1.2*(.25+.75*length/avg))
        scores.append(score)
    return scores

def order(scores):return sorted(range(len(scores)),key=lambda i:scores[i],reverse=True)
def rrf(*rankings,k=60):
    scores={}
    for ranking in rankings:
        for i,item in enumerate(ranking):scores[item]=scores.get(item,0)+1/(k+i+1)
    return sorted(scores,key=scores.get,reverse=True)

def neural(action,q,texts,trace):
    exe=os.getenv("SIMON_RETRIEVAL_PYTHON","")
    if not exe:return None
    worker=Path(__file__).resolve().with_name("retrieval_worker.py")
    try:
        proc=subprocess.run([exe,str(worker)],input=json.dumps({"action":action,"question":q,"texts":texts}),capture_output=True,text=True,encoding="utf-8",timeout=45,env={**os.environ,"HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1","HF_HUB_DISABLE_TELEMETRY":"1"})
        if proc.returncode:raise RuntimeError("worker exit "+str(proc.returncode))
        values=json.loads(proc.stdout)
        if len(values)!=len(texts) or not all(isinstance(x,(int,float)) and math.isfinite(x) for x in values):raise ValueError("invalid scores")
        trace("retrieval_neural",action,str(len(values))+" scores")
        return values
    except Exception as exc:
        trace("retrieval_fallback",action,type(exc).__name__+": "+str(exc)[:100])
        return None

def rank(q,docs,trace=lambda *a:None, scorer=neural):
    candidates=[]
    for i,d in enumerate(docs):
        body=d.get("body") or d.get("text") or d.get("excerpt","")
        for p in chunks(body):
            candidates.append({"doc":i,"text":p})
    if not candidates:return []
    texts=[docs[c["doc"]]["title"]+"\n"+c["text"] for c in candidates]
    lexical=bm25(q,texts);lex=order(lexical)
    # Bound neural work while retaining diverse source candidates.
    pool=lex[:60]
    dense=scorer("embed",q,[texts[i] for i in pool],trace)
    fused=rrf(pool,[pool[i] for i in order(dense)]) if dense is not None else pool
    top=fused[:20]
    cross=scorer("rerank",q,[texts[i] for i in top],trace)
    ranked=[top[i] for i in order(cross)] if cross is not None else top
    trace("retrieval_mode","ranker",("BM25 + semantic" if dense is not None else "BM25 only")+(" + cross-encoder" if cross is not None else " (no cross-encoder)"))
    out=[]
    for i in ranked:
        if lexical[i]<=0 and dense is None and cross is None:continue
        c=candidates[i];out.append(c)
        trace("retrieval_rank",docs[c["doc"]]["title"],str(len(out))+" | "+c["text"])
    return out

def context_for(q,docs,trace=lambda *a:None,scorer=neural):
    ranked=rank(q,docs,trace,scorer)
    chosen=[];used=set();budget=2300
    # Prefer one strong complete chunk per source, then fill remaining room.
    for c in ranked:
        if c["doc"] in used:continue
        title=docs[c["doc"]]["title"][:80]
        line=title+"\n"+c["text"]
        if len(line)>budget:continue
        chosen.append(c);used.add(c["doc"]);budget-=len(line)+2
        if len(chosen)>=5:break
    for c in ranked:
        if c in chosen or len(chosen)>=6:continue
        line=docs[c["doc"]]["title"][:80]+"\n"+c["text"]
        if len(line)>budget:continue
        if any(c["doc"]==x["doc"] and len(set(tokens(c["text"]))&set(tokens(x["text"])))/max(1,len(set(tokens(c["text"]))))>.75 for x in chosen):continue
        chosen.append(c);budget-=len(line)+2
    return chosen
