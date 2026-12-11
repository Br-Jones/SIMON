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
def extract(question,doc,generate):
    body=passage(question,doc.get("body") or doc.get("text") or doc.get("excerpt",""))
    if not body:return None
    raw=generate("Extract ONE exact contiguous passage (up to 90 words) that directly answers the question about the correct entity and property. Copy the text verbatim; do not paraphrase or add quotation marks. If absent or wrong entity return NO_ANSWER. Question: "+question,[],doc["title"]+"\n"+body).strip()
    if raw.upper().rstrip(".")=="NO_ANSWER":return None
    quote=clean(raw.strip('"“”'))
    if len(quote)<8 or len(quote)>700 or quote not in body:return None
    # Validate relevance independently before admitting the source.
    verdict=generate("Does this exact passage directly answer the question about the intended entity, requested event or property? Reply YES or NO only. Question: "+question,[],doc["title"]+"\n"+quote).strip().upper().rstrip(".!")
    return {**doc,"text":quote} if verdict=="YES" else None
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
            out.extend(wikipedia(queries[0] if queries else query,3))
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
                item=extract(question,doc,generate)
                if item:accepted.append(item);trace("v2_accepted",doc["title"],"Exact passage and relevance check passed")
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
            if len({domain(d) for d in accepted})>=2:break
            if r+1<rounds:trace("v2_retry","agent","Looking for additional evidence")
    if not accepted:analyze([d for d in local_docs if d.get("provider")!="manual"][:limit])
    if not accepted:
        return "I couldn't extract a directly relevant answer from the available sources. Check Activity for retrieval and extraction details.","no_evidence",[],collected
    # Keep the same 2048-token llama.cpp context budget; compact verbatim passages.
    chosen=accepted[:4]
    context="\n".join(f"Source {i}: {d['title'][:100]} — {d['text'][:600]}" for i,d in enumerate(chosen,1))
    trace("v2_evaluate","local model",str(len(chosen))+" accepted passages")
    try:
        verdict=generate("Compare these passages for the exact question. Return AGREE if compatible and sufficient, CONFLICT if they disagree, or INSUFFICIENT if none directly answers. One label only. Question: "+question,[],context).strip().upper().rstrip(".!")
        if verdict=="AGREE":
            trace("v2_compose","local model","Composing from extracted passages")
            answer=generate("Answer the question naturally in one short sentence, using only these extracted passages. Do not introduce facts, numbers or citations not in the passages. Question: "+question,[],context).strip()
            if answer and numeric_claims(answer,context):
                check=generate("Is every claim in this answer directly supported by the passages, for the exact requested entity and property? Reply YES or NO. Question: "+question+"\nAnswer: "+answer,[],context).strip().upper().rstrip(".!")
                if check=="YES":
                    return answer,"v2_evidence_checked",source_info(chosen),collected
        trace("v2_fallback","agent","Evaluation or composition not supported")
    except Exception as e:trace("v2_model_failed","local model",error_detail(e))
    return "I found these relevant passages, but couldn't confirm a synthesized answer:\n\n"+"\n\n".join(d["title"]+": "+d["text"] for d in chosen[:2]),"evidence_only",source_info(chosen[:2]),collected
