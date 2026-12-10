"""Bounded retrieval, claim-level evidence checks, and revision. Not a truth guarantee."""
import json,re,time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit
from .knowledge import terms
from .evidence import numeric_claims
from .providers import registry,public_queries
MAX_SOURCES=4
def parse_json(raw):
    raw=raw.strip()
    if raw.startswith("\x60\x60\x60"):
        raw=re.sub(r"^\x60\x60\x60(?:json)?\s*|\s*\x60\x60\x60$","",raw)
    return json.loads(raw)
def normalized(s):
    return " ".join(s.casefold().split())
def rank(question,docs):
    wanted=set(terms(question));unique={}
    for d in docs:
        body=d.get("excerpt") or d.get("text") or d.get("body","")
        if not body or not d.get("title"):continue
        title=set(terms(d["title"])); overlap=wanted & set(terms(body))
        score=3*len(wanted&title)+len(overlap)
        if not score:continue
        key=d.get("url") or d["title"]
        item={**d,"text":body,"score":score}
        if key not in unique or score>unique[key]["score"]:unique[key]=item
    return sorted(unique.values(),key=lambda d:d["score"],reverse=True)[:MAX_SOURCES]
def bundle(docs):
    return "\n".join(f"[{i}] {d['title'][:120]} ({d['provider']}): {d['text'][:650]}" for i,d in enumerate(docs,1))
def check_claims(claims,docs):
    if not isinstance(claims,list) or not 1<=len(claims)<=6:return False
    for c in claims:
        if not isinstance(c,dict):return False
        claim=c.get("claim");quote=c.get("quote");sid=c.get("source")
        if not isinstance(claim,str) or not claim.strip() or len(claim)>280 or not isinstance(quote,str) or len(quote.strip())<8 or type(sid) is not int or not 1<=sid<=len(docs):return False
        evidence=docs[sid-1]["text"][:650]
        if normalized(quote) not in normalized(evidence) or not numeric_claims(claim,quote):return False
    return True
def research(question,public_question,local_docs,generate,allowed,mode="adaptive",trace=lambda *a:None,providers=None):
    providers=registry() if providers is None else providers
    pool=list(local_docs); seen_queries=set(); collected=[]
    queries=public_queries(public_question)
    def retrieve(q):
        if not allowed() or q in seen_queries:return
        seen_queries.add(q)
        # All providers are registered functions, not model-generated URLs.
        chosen=list(providers.items())
        def call(entry):
            name,fn=entry
            if not allowed():return []
            trace("search",name,q)
            try:
                out=fn(q)
                trace("retrieved",name,str(len(out)))
                return out
            except Exception as e:
                trace("provider_failed",name,type(e).__name__)
                return []
        with ThreadPoolExecutor(max_workers=3) as executor:
            for batch in executor.map(call,chosen):
                if not allowed():break
                pool.extend(batch);collected.extend(batch)
    if not local_docs or mode=="deep":
        if queries:retrieve(queries[0])
    attempts=1 if mode=="fast" else 2
    for attempt in range(attempts):
        docs=rank(question,pool)
        if not docs and queries:retrieve(queries[-1]);docs=rank(question,pool)
        if docs:
            evidence=bundle(docs)
            trace("draft","local model",str(len(docs))+" sources")
            try:
                raw=generate('Extract only directly supported claims answering the question. Return JSON array of objects with keys claim, source (integer ID), quote (exact contiguous words from that source). At most 3 short claims. No markdown. If insufficient return []. Question: '+question,[],evidence)
                claims=parse_json(raw)
                if check_claims(claims,docs):
                    candidate=" ".join(c["claim"].strip() for c in claims)
                    trace("verify","local model","Checking relevance, entailment and conflicts")
                    verdict=generate("Act as a skeptical fact checker. Is the answer responsive and is EVERY claim entailed by the quoted evidence, without conflicts or unsupported details? Return only PASS or FAIL. Question: "+question+"\nAnswer: "+candidate,[],evidence)
                    if verdict.strip().upper()=="PASS":
                        ids=list(dict.fromkeys(c["source"] for c in claims))
                        sources=[{k:docs[i-1].get(k,"") for k in ("title","url","provider")} for i in ids]
                        trace("complete","agent","Evidence checks passed")
                        return candidate,"source_checked",sources,collected
                trace("rejected","agent","Unsupported claims or invalid citations")
            except Exception as e:trace("rejected","agent",type(e).__name__)
        if attempt+1<attempts and queries:
            trace("retry","agent","Expanding evidence")
            retrieve(queries[-1])
    return "I couldn't establish a reliable answer from the available evidence. I won't guess.","unconfirmed",[],collected
