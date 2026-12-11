"""V2: separate planning, per-source extraction, evaluation and presentation."""
import re,os,time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit
from .knowledge import terms,wikipedia
from .providers import websearch,public_queries,academic_question,crossref
from .evidence import numeric_claims
from .agent import error_detail,source_info
from .web_reader import read_page

def clean(s):return " ".join(s.split())
def plan(question,generate):
    # Only current public question is supplied here; no private history or documents.
    try:
        out=generate("Research planner. Return one concise web search query (not an answer) with subject and requested property. Question: "+question,[]).strip()
        if 2<=len(out)<=200 and "\n" not in out and not out.startswith(("http","{","[")):return out
    except Exception:pass
    return question[:240]
def passage(question,body):
    body=clean(body)
    if len(body)<=1800:return body
    words=set(terms(question))
    chunks=[body[i:i+1500] for i in range(0,len(body),1100)]
    def score(s):return len(words & set(re.findall(r"\b[a-z0-9]+\b",s.lower())))
    return max(chunks,key=score)[:1800]
def numbered_passages(question,body):
    # Select actual source text in Python; the model only selects an identifier.
    blocks=re.split(r"(?<=[.!?])\s+(?=[A-Z])|\n+",body)
    blocks=[clean(x) for x in blocks if clean(x)]
    windows=[]
    for i,block in enumerate(blocks):
        text=" ".join(blocks[max(0,i-1):i+2])
        if len(text)>650:text=block[:650]
        if text not in windows:windows.append(text)
    words=set(terms(question))
    def score(x):
        n=len(words & set(re.findall(r"\b[a-z0-9]+\b",x.lower())))
        if re.search(r"\b(?:how tall|how far|when|distance|height)\b",question,re.I) and re.search(r"\d",x):n+=2
        return n
    return sorted(windows,key=score,reverse=True)[:3]

def extract(question,doc,generate,trace=lambda *a:None):
    body=doc.get("body") or doc.get("text") or doc.get("excerpt","")
    blocks=numbered_passages(question,body[:50000])
    if not blocks:return None
    context=doc["title"]+"\n"+"\n".join(f"[{i}] {p}" for i,p in enumerate(blocks,1))
    raw=generate("Select the passage that directly answers the question about the intended entity and property. Reply with just its number 1, 2, or 3, or 0 if none answers. Question: "+question,[],context).strip()
    match=re.fullmatch(r"(?:passage\s*)?\[?([0-3])\]?[.!]?",raw,re.I)
    if not match:
        trace("v2_invalid_selection",doc["title"],raw[:100])
        return None
    index=int(match[1])
    if not 1<=index<=len(blocks):
        trace("v2_no_answer",doc["title"],"No relevant passage selected")
        return None
    return {**doc,"text":blocks[index-1]}
def domain(doc):
    return (urlsplit(doc.get("url","")).hostname or "").removeprefix("www.") or "local"
def search_sources(query,question,allowed,limit,trace):
    if not allowed():return []
    out=[]
    if os.getenv("SIMON_SEARXNG_URL"):
        try:
            trace("v2_search","SearXNG",query)
            hits=websearch(query)[:limit]
            def fetch(d):
                if not allowed():return None
                try:
                    text=read_page(d["url"],allowed)
                    if len(text)<80:return None
                    trace("v2_read",domain(d),"Page read")
                    return {**d,"provider":"Web page","text":text}
                except Exception as e:
                    trace("v2_read_failed",domain(d),error_detail(e))
                    return None
            with ThreadPoolExecutor(max_workers=3) as pool:
                out.extend(d for d in pool.map(fetch,hits) if d)
        except Exception as e:trace("v2_search_failed","SearXNG",error_detail(e))
    else:trace("v2_search","SearXNG","Not configured; using encyclopedia fallback")
    if allowed():
        try:
            # Encyclopedia API uses entity-focused query as supplementary evidence.
            queries=public_queries(question)
            trace("v2_search","Wikipedia",queries[0] if queries else query)
            out.extend(wikipedia((queries[0] if queries else query) if query!=question[:240] else query,3))
        except Exception as e:trace("v2_search_failed","Wikipedia",error_detail(e))
    if allowed() and academic_question(question):
        try:out.extend(crossref(query))
        except Exception as e:trace("v2_search_failed","Crossref",error_detail(e))
    return out
def research_v2(question,public_question,local_docs,generate,allowed,mode="adaptive",trace=lambda *a:None,limit=5,rounds=2,search=search_sources):
    limit=min(limit,3 if mode=="fast" else 10 if mode=="deep" else 5)
    rounds=1 if mode=="fast" else min(rounds,3)
    accepted=[];seen=set();collected=[];attempted=0
    def analyze(docs):
        nonlocal attempted
        for doc in docs:
            if attempted>=limit*rounds:break
            key=doc.get("url") or doc.get("id") or doc.get("title")
            if not key or key in seen:continue
            seen.add(key);attempted+=1
            trace("v2_extract",doc.get("provider","local"),doc["title"])
            try:
                item=extract(question,doc,generate,trace)
                if item:accepted.append(item);trace("v2_accepted",doc["title"],"Source passage selected")
                else:trace("v2_rejected",doc["title"],"No answer-bearing passage")
            except Exception as e:trace("v2_extract_failed",doc["title"],error_detail(e))
    # Prefer manually supplied facts; don't let stale unrelated cached results suppress retrieval.
    analyze([d for d in local_docs if d.get("provider")=="manual"][:2])
    private_answer=bool(accepted)
    if not private_answer and allowed():
        trace("v2_plan","local model","Planning public query")
        query=plan(public_question,generate)
        for r in range(rounds):
            if not allowed():break
            docs=search(query if r==0 else public_question[:240],public_question,allowed,limit,trace)
            collected.extend(docs)
            analyze(docs[:limit])
            if accepted and (len({domain(d) for d in accepted})>=2 or not os.getenv("SIMON_SEARXNG_URL")):break
            if r+1<rounds:trace("v2_retry","agent","Looking for additional evidence")
    if not accepted:analyze([d for d in local_docs if d.get("provider")!="manual"][:limit])
    if not accepted:
        if collected:
            docs=collected[:2]
            return "I retrieved sources but could not select a reliable answer passage:\n\n"+"\n\n".join(d["title"]+": "+passage(question,d.get("text",""))[:400] for d in docs),"evidence_only",source_info(docs),collected
        return "I couldn't retrieve or select relevant evidence. Check Activity for provider errors.","no_evidence",[],collected
    # Keep the same 2048-token llama.cpp context budget; compact verbatim passages.
    chosen=accepted[:4]
    context="\n".join(f"Source {i}: {d['title'][:100]} — {d['text'][:600]}" for i,d in enumerate(chosen,1))
    trace("v2_evaluate","local model",str(len(chosen))+" accepted passages")
    try:
        verdict=generate("Compare these passages for the exact question. Return AGREE if compatible and sufficient, CONFLICT if they disagree, or INSUFFICIENT if none directly answers. One label only. Question: "+question,[],context).strip().upper().rstrip(".!")
        if verdict=="AGREE" or (len(chosen)==1 and verdict!="CONFLICT"):
            trace("v2_compose","local model","Composing from extracted passages")
            answer=generate("Answer the question naturally in one short sentence, using only these extracted passages. Do not introduce facts, numbers or citations not in the passages. Question: "+question,[],context).strip()
            if answer and numeric_claims(answer,context):
                check=generate("Is every claim in this answer directly supported by the passages, for the exact requested entity and property? Reply YES or NO. Question: "+question+"\nAnswer: "+answer,[],context).strip().upper().rstrip(".!")
                if check=="YES":
                    return answer,"v2_evidence_checked",source_info(chosen),collected
        trace("v2_fallback","agent","Evaluation or composition not supported")
    except Exception as e:trace("v2_model_failed","local model",error_detail(e))
    return "I found these relevant passages, but couldn't confirm a synthesized answer:\n\n"+"\n\n".join(d["title"]+": "+d["text"] for d in chosen[:2]),"evidence_only",source_info(chosen[:2]),collected
