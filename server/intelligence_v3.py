"""Experimental fact-first QA. All model calls are local; public queries use only current input."""
import re,os,json
from urllib.parse import urlsplit
from concurrent.futures import ThreadPoolExecutor
from .intelligence_v2 import numbered_passages,plan,prioritize,domain
from .providers import websearch,public_queries
from .knowledge import wikipedia
from .web_reader import read_page
from .agent import source_info,error_detail
from .evidence import numeric_claims

SOCIAL=("facebook.com","instagram.com","tiktok.com","x.com","twitter.com","reddit.com","youtube.com")
def host_is(host,suffix):
    return host==suffix or host.endswith("."+suffix)
def source_weight(doc):
    h=domain(doc)
    if any(host_is(h,x) for x in SOCIAL):return 0
    if h.endswith((".gov",".edu",".ac.uk")):return 4
    if any(host_is(h,x) for x in ("si.edu","rmg.co.uk","britannica.com","bbc.com","bbc.co.uk","history.com")):return 3
    if host_is(h,"wikipedia.org"):return 2
    return 2 # Unknown does not mean false; weights are retrieval preferences only.
def norm(s):
    s=s.casefold().replace("’","'")
    s=re.sub(r"(?<=\d),(?=\d)","",s)
    s=re.sub(r"(?<=\d)\s+(?=\d{3}\b)","",s)
    words="zero one two three four five six seven eight nine ten eleven twelve".split()
    s=re.sub(r"\b(?:"+"|".join(words)+r")\b",lambda m:str(words.index(m.group())),s)
    s=re.sub(r"\b(?:metres|meters|metre|meter)\b","m",s)
    s=re.sub(r"\b(?:kilometres|kilometers|kilometre|kilometer)\b","km",s)
    return re.sub(r"[\s,]+","",s).strip()
def answer_kind(q):
    if re.match(r"\s*when\b",q,re.I):return "date"
    if re.match(r"\s*how (?:many|much|tall|far|fast|long|high|heavy|old|wide)\b",q,re.I) or re.search(r"\b(?:speed|distance|height|population)\b",q,re.I):return "quantity"
    if re.match(r"\s*(?:who wrote|who invented|who discovered|who was the first)\b",q,re.I):return "name"
    return "description"
def parse_fact(raw,blocks):
    # The model supplies a passage number and a short value copied from that passage.
    # Never trust model-generated quotations; retrieve the original in Python.
    try:
        obj=json.loads(raw.strip())
        i=obj["passage"];value=obj["value"]
        if type(i)!=int or not 1<=i<=len(blocks) or not isinstance(value,str):return None
        value=value.strip()
        if not 1<=len(value)<=220 or not norm(value) or norm(value) not in norm(blocks[i-1]):return None
        return value,blocks[i-1]
    except (ValueError,TypeError,KeyError):return None
def extract_fact(q,doc,generate,trace):
    body=doc.get("body") or doc.get("text") or doc.get("excerpt","")
    blocks=numbered_passages(q,body[:50000])
    # Always include introductory material for definitional questions; preserve full sentences.
    intro=" ".join(body.split())[:600]
    if intro and intro not in blocks:blocks=[intro]+blocks[:2]
    if not blocks:return None
    kind=answer_kind(q)
    context=doc["title"]+"\n"+"\n".join(f"[{i}] {p}" for i,p in enumerate(blocks,1))
    trace("qa_candidates",doc["title"],context)
    prompt=("Extract the exact requested fact, not a related fact. For dates distinguish launch, arrival, landing, and return. "
            "For quantities copy the value and unit together; for names preserve every initial. "
            "Return JSON only: {\"passage\":1,\"value\":\"verbatim answer span\"}. "
            "If no passage directly answers the question return {\"passage\":0,\"value\":\"\"}. "
            "Requested answer type: "+kind+". Question: "+q)
    raw=generate(prompt,[],context)
    trace("qa_extractor_output",doc["title"],raw)
    item=parse_fact(raw,blocks)
    if not item:
        # One focused retry: use top passage and lead, ask for a directly copied answer span.
        retry_blocks=blocks[:2]
        ctx=doc["title"]+"\n"+"\n".join(f"[{i}] {p}" for i,p in enumerate(retry_blocks,1))
        raw=generate("Read the source. Copy the shortest answer to the exact question, not another event or property. JSON only: {\"passage\":1,\"value\":\"exact text\"} or {\"passage\":0,\"value\":\"\"}. Question: "+q,[],ctx)
        trace("qa_extractor_retry",doc["title"],raw)
        item=parse_fact(raw,retry_blocks)
    if not item:return None
    value,p=item
    verdict=generate("Does the copied value answer the exact question, for the correct entity, event, and property, in this passage? A launch date is not a landing date. Reply YES or NO only. Question: "+q+"\nValue: "+value,[],p).strip().upper().rstrip(".!")
    trace("qa_fact_verdict",doc["title"],verdict)
    if verdict!="YES":return None
    return {**doc,"text":p,"value":value}

def search_sources(query,question,allowed,limit,trace):
    if not allowed():return []
    docs=[]
    if os.getenv("SIMON_SEARXNG_URL"):
        try:
            trace("qa_search","SearXNG",query)
            hits=websearch(query)
            for d in hits:trace("qa_hit",d["title"],d.get("url",""))
            # Prefer credible, distinct sources; retain unknown sites, skip social for factual QA.
            hits=sorted(hits,key=source_weight,reverse=True)
            selected=[];hosts=set()
            for d in hits:
                h=domain(d)
                if source_weight(d)==0 or h in hosts:continue
                hosts.add(h);selected.append(d)
                if len(selected)>=limit:break
            def fetch(d):
                if not allowed():return None
                try:
                    body=read_page(d["url"],allowed)
                    trace("qa_read",d["title"],d["url"]+" | "+str(len(body))+" chars")
                    return {**d,"text":body,"provider":"Web page"} if len(body)>=80 else None
                except Exception as exc:trace("qa_read_failed",d["title"],error_detail(exc));return None
            with ThreadPoolExecutor(max_workers=4) as pool:
                docs.extend(d for d in pool.map(fetch,selected) if d)
        except Exception as exc:trace("qa_search_failed","SearXNG",error_detail(exc))
    if allowed():
        try:
            subject=public_queries(question)[0]
            trace("qa_search","Wikipedia",subject)
            docs.extend(wikipedia(subject,3))
        except Exception as exc:trace("qa_search_failed","Wikipedia",error_detail(exc))
    return docs

def research_v3(question,public_question,local_docs,generate,allowed,mode="adaptive",trace=lambda *a:None,limit=5,rounds=2,search=search_sources):
    limit=min(limit,3 if mode=="fast" else 10 if mode=="deep" else 5)
    rounds=1 if mode=="fast" else min(rounds,3)
    facts=[];seen=set();collected=[]
    def analyze(docs):
        for d in docs:
            key=d.get("url") or d.get("id") or d["title"]
            if key in seen:continue
            seen.add(key)
            try:
                fact=extract_fact(question,d,generate,trace)
                if fact:
                    facts.append(fact);trace("qa_fact_accepted",d["title"],fact["value"]+"\n"+fact["text"])
                else:trace("qa_fact_rejected",d["title"],"No supported answer span")
            except Exception as exc:trace("qa_extract_failed",d["title"],error_detail(exc))
    analyze([d for d in local_docs if d.get("provider")=="manual"][:2])
    private=bool(facts)
    if not private and allowed():
        query=plan(public_question,generate)
        for r in range(rounds):
            if not allowed():break
            # Retry based only on current public question, never private sources or history.
            if r:
                query=public_question[:240] if r==1 else public_question[:200]+" exact answer"
                trace("qa_retry","agent",query)
            docs=search(query,public_question,allowed,limit,trace);collected.extend(docs)
            ranked=sorted(prioritize(question,docs),key=source_weight,reverse=True)
            analyze(ranked[:limit])
            groups={}
            for f in facts:groups.setdefault(norm(f["value"]),set()).add(domain(f))
            if any(len(g)>=2 for g in groups.values()):break
            if facts and not os.getenv("SIMON_SEARXNG_URL"):break
    if not facts:analyze([d for d in local_docs if d.get("provider")!="manual"][:limit])
    if not facts:
        return "I couldn't find a passage that directly answers that question.","no_evidence",[],collected
    # Group exact normalized facts; prefer independent publishers, then source preference.
    groups={}
    for f in facts:groups.setdefault(norm(f["value"]),[]).append(f)
    ranked=sorted(groups.values(),key=lambda g:(len({domain(d) for d in g}),max(source_weight(d) for d in g)),reverse=True)
    chosen=ranked[0]
    kind=answer_kind(question)
    if kind in {"date","quantity","name"} and len(ranked)>1:
        # Resolve semantic equivalence (different units/date formatting) with explicit evidence.
        context="\n".join(d["title"]+": "+d["value"]+" | "+d["text"][:320] for d in facts[:5])
        verdict=generate("Do these extracted values answer the same requested fact and agree (allow equivalent units and date formatting)? Reply YES or NO only. Question: "+question,[],context).strip().upper().rstrip(".!")
        trace("qa_conflict","agent",verdict+"\n"+context)
        if verdict=="YES":chosen=facts
        elif len({domain(d) for d in chosen})<2 or (len(ranked)>1 and len({domain(d) for d in chosen})<=len({domain(d) for d in ranked[1]})):
            return "I found conflicting answers: "+"; ".join(d["title"]+": "+d["value"] for d in facts[:4])+". I can't confirm which is correct.","conflicting_evidence",source_info(facts[:4]),collected
    elif kind=="description":chosen=sorted(facts,key=source_weight,reverse=True)
    chosen=chosen[:3]
    context="\n".join(d["title"]+": VALUE "+d["value"]+"\nPASSAGE "+d["text"][:550] for d in chosen)
    trace("qa_answer_context","agent",context)
    # Keep short factual values intact; do not ask the model to perform conversions.
    answer=generate("Answer naturally in one short sentence using the supplied extracted VALUE(s) and passages. Preserve exact names, dates, values and units. Do not add conversions, extra dates or unrelated details. If insufficient reply NO_ANSWER. Question: "+question,[],context).strip()
    trace("qa_answer","agent",answer)
    # Short answers must retain a selected value; numeric checking alone does not establish meaning.
    exact=kind=="description" or any(norm(d["value"]) in norm(answer) for d in chosen)
    if answer.upper().rstrip(".!")!="NO_ANSWER" and exact and numeric_claims(answer,context):
        verdict=generate("Does this answer directly answer the question with the same subject, event, property and value as the evidence, without unsupported claims? Reply YES or NO only. Question: "+question+"\nAnswer: "+answer,[],context).strip().upper().rstrip(".!")
        trace("qa_final_verdict","agent",verdict)
        if verdict=="YES":return answer,"qa_checked",source_info(chosen),collected
    # Direct extracted value is explicitly labeled, not a verified synthesis.
    if kind!="description" and len(chosen)==1:
        return chosen[0]["value"],"source_extracted",source_info(chosen),collected
    return "I found relevant evidence but couldn't confirm a synthesized answer:\n"+"\n".join(d["title"]+": "+d["value"] for d in chosen),"evidence_only",source_info(chosen),collected
