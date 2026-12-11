"""Bounded retrieval, claim-level evidence checks, and revision. Not a truth guarantee."""
import json,re,time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit
from .knowledge import terms
from .evidence import numeric_claims
from .providers import registry,public_queries,academic_question
import httpx
from .direct_facts import direct_fact
MAX_SOURCES=4
def parse_json(raw):
    raw=raw.strip()
    if raw.startswith("\x60\x60\x60"):
        raw=re.sub(r"^\x60\x60\x60(?:json)?\s*|\s*\x60\x60\x60$","",raw)
    return json.loads(raw)
def normalized(s):
    return " ".join(s.casefold().split())
def relevant_passage(question,body):
    wanted=set(terms(question))
    measurement=bool(re.search(r"\b(?:how tall|how high|height|elevation)\b",question,re.I))
    sentences=re.split(r"(?<=[.!?])\s+|\n",body)
    if len(sentences)<2:return body[:650]
    def score(s):
        points=len(wanted & set(terms(s)))
        if measurement and re.search(r"\d[\d,.]*\s*(?:m\b|metres?|meters?|feet|ft\b)",s,re.I):points+=7
        return points
    best=max(range(len(sentences)),key=lambda i:score(sentences[i]))
    if len(body)<=650:return body
    return " ".join(sentences[max(0,best-1):best+2])[:650] or body[:650]

def rank(question,docs):
    wanted=set(terms(question));unique={}
    queries=public_queries(question)
    entity=normalized(queries[0]) if queries else ""
    academic=academic_question(question)
    for d in docs:
        body=d.get("body") or d.get("text") or d.get("excerpt","")
        if not body or not d.get("title"):continue
        provider=d.get("provider","")
        if not academic and provider in {"OpenAlex","Crossref"}:continue
        title=set(terms(d["title"])); overlap=wanted & set(terms(body))
        score=3*len(wanted&title)+len(overlap)
        if not score:continue
        if entity and normalized(d["title"])==entity:score+=20
        if provider=="Wikipedia":score+=5
        if provider=="manual":score+=5
        if provider=="Wikidata":score-=2
        key=d.get("url") or d["title"]
        item={**d,"text":relevant_passage(question,body),"score":score}
        if key not in unique or score>unique[key]["score"]:unique[key]=item
    ranked=sorted(unique.values(),key=lambda d:d["score"],reverse=True)
    exact=[d for d in ranked if normalized(d["title"])==entity]
    # A named entity's exact article outranks similarly named people and events.
    if exact:
        ranked=exact
    distinct={}
    for d in ranked:
        key=normalized(d["title"])
        if key not in distinct or (d.get("provider")=="Wikipedia" and distinct[key].get("provider")!="Wikipedia"):
            distinct[key]=d
    return list(distinct.values())[:MAX_SOURCES]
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
def error_detail(exc):
    if isinstance(exc,httpx.HTTPStatusError):return "HTTP "+str(exc.response.status_code)
    if isinstance(exc,httpx.TimeoutException):return "Request timed out"
    if isinstance(exc,httpx.ConnectError):return "Connection/DNS/TLS failure"
    return type(exc).__name__

def source_info(docs):
    return [{k:d.get(k,"") for k in ("title","url","provider")} for d in docs]

def research(question,public_question,local_docs,generate,allowed,mode="adaptive",trace=lambda *a:None,providers=None):
    providers=registry() if providers is None else providers
    pool=list(local_docs); seen_queries=set(); collected=[]; failures=[]; successes=[]; fallback=None
    queries=public_queries(public_question)
    def retrieve(q):
        if not allowed() or q in seen_queries:return
        seen_queries.add(q)
        # All providers are registered functions, not model-generated URLs.
        chosen=[(name,fn) for name,fn in providers.items() if academic_question(question) or name not in {"OpenAlex","Crossref"}]
        def call(entry):
            name,fn=entry
            if not allowed():return []
            trace("search",name,q)
            try:
                out=fn(q)
                successes.append(name)
                trace("retrieved",name,str(len(out)))
                return out
            except Exception as e:
                failures.append(name)
                trace("provider_failed",name,error_detail(e))
                return []
        with ThreadPoolExecutor(max_workers=3) as executor:
            for batch in executor.map(call,chosen):
                if not allowed():break
                pool.extend(batch);collected.extend(batch)
    if not rank(question,local_docs) or mode=="deep" or public_question.lower().startswith(("look up ","search wikipedia for ")):
        if queries:retrieve(queries[0])
    attempts=1 if mode=="fast" else 2
    for attempt in range(attempts):
        docs=rank(question,pool)
        if not docs and queries:retrieve(queries[-1]);docs=rank(question,pool)
        if docs:
            for doc in docs:
                fact=direct_fact(question,doc)
                if fact:
                    trace("complete","extractor","Property extracted from matching source")
                    return fact,"source_extracted",source_info([doc]),collected
            evidence=bundle(docs)
            trace("draft","local model",str(len(docs))+" sources")
            try:
                # Plain text generation is more reliable than complex JSON on a 1.7B model.
                # Do not ask it to copy long verbatim quotes into a tiny output budget.
                candidate=generate("Answer only the exact question in one short sentence using the most relevant source. Do not add unrelated facts. Keep people and events distinct. For dates distinguish event dates from surrounding date ranges. If insufficient reply INSUFFICIENT. Do not include citation numbers or markdown. Question: "+question,[],evidence).strip()
                if candidate.upper().rstrip(".!")=="INSUFFICIENT" or not candidate:
                    trace("rejected","agent","Model found insufficient evidence")
                elif not numeric_claims(candidate,"\n".join(d["text"][:650] for d in docs)):
                    trace("rejected","agent","Answer contains numbers absent from evidence")
                else:
                    trace("verify","local model","Checking answer against passages")
                    verdict=generate("Classify the answer using only the sources. Check that each fact belongs to the exact named person or event, and that any measurement or date describes the requested property, not a related property or time span. SUPPORTED if all material claims are supported and answer is relevant; PARTIAL if relevant but evidence incomplete; UNSUPPORTED if contradicted, invented, or irrelevant. Reply with one label only. Question: "+question+"\nAnswer: "+candidate,[],evidence).strip().upper().rstrip(".!")
                    if verdict=="SUPPORTED":
                        trace("complete","agent","Source consistency check passed")
                        return candidate,"source_checked",source_info(docs),collected
                    trace("rejected","agent","Verifier: "+(verdict[:50] or "empty response"))
                    if verdict=="PARTIAL":
                        # Return evidence, not the unverified generated candidate.
                        fallback=docs
            except Exception as e:
                trace("model_failed","local model",error_detail(e))
            # Raw excerpts remain available even if the model fails or rejects its draft.
            fallback=docs
        if attempt+1<attempts and queries:
            trace("retry","agent","Expanding evidence")
            retrieve(queries[-1])
    if fallback:
        trace("complete","agent","Showing retrieved excerpts; answer not verified")
        excerpts="\n\n".join(d["title"]+": "+d["text"][:450] for d in fallback[:2])
        return "I found these source excerpts, but couldn't verify a direct answer:\n\n"+excerpts,"evidence_only",source_info(fallback[:2]),collected
    if not allowed() and not seen_queries:
        return "I found no relevant local knowledge. Online lookup is disabled; enable public internet and automatic factual lookup to search.","lookup_disabled",[],collected
    if failures and not successes:
        return "Internet lookup failed for every attempted provider. Check the Activity panel or run Search diagnostics.","lookup_failed",[],collected
    return "The search returned no relevant evidence. Try a more specific question or add a source to the Knowledge Library.","no_evidence",[],collected
