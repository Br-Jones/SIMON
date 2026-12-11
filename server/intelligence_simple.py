"""Simple retrieval + two local agent roles; no mandatory model approval gates."""
import os,re
from concurrent.futures import ThreadPoolExecutor
from .knowledge import terms,wikipedia
from .providers import websearch,public_queries
from .intelligence_v3 import source_weight,host_is
from .intelligence_v2 import domain
from .web_reader import read_page
from .agent import source_info,error_detail
from .evidence import numeric_claims

def publisher(d):
    h=domain(d)
    for root in ("wikipedia.org","nasa.gov","si.edu","bbc.com","bbc.co.uk"):
        if host_is(h,root):return "bbc" if root.startswith("bbc.") else root
    return h

def public_query(q):
    return re.sub(r"^\s*(?:look up|search wikipedia for)\s+","",q,flags=re.I).strip()[:240]

def passages(q,body):
    # Preserve sentence context, favor actual prose over menus or keyword-only headings.
    parts=re.split(r"\n+|(?<!\b[A-Z])(?<=[.!?])\s+(?=[A-Z])",body[:50000])
    units=[]
    for p in parts:
        p=" ".join(p.split())
        if len(p)<35:continue
        if re.match(r"^(?:skip to|cookie settings|subscribe|sign in|suggested searches|table of contents|share this|related articles)\b",p,re.I):continue
        if len(p)>650:
            words=p.split();picks=[" ".join(words[i:i+65]) for i in range(0,len(words),48)]
            units.extend(x for x in picks if len(x)>=35)
        else:units.append(p)
    words=set(terms(q))
    cues=[]
    if re.search(r"\b(?:how tall|height|elevation)\b",q,re.I):cues=["height","elevation","high","above sea level"]
    elif re.search(r"\b(?:how far|distance)\b",q,re.I):cues=["distance","average","away","kilometers","kilometres","miles"]
    elif re.search(r"\b(?:how many|number of)\b",q,re.I):cues=["number","total","eight","count"]
    elif re.search(r"\bwhen\b",q,re.I):cues=["january","february","march","april","may","june","july","august","september","october","november","december"]
    elif re.search(r"\bwho (?:is|was)\b",q,re.I):cues=[" was "," is ","known for"]
    def score(p):
        low=p.lower(); tokens=set(re.findall(r"[a-z0-9]+",low))
        overlap=len(words&tokens)
        n=overlap*3+sum(2 for cue in cues if cue in low)
        if re.search(r"\b(?:how tall|how far|how many|when|speed|distance|height)\b",q,re.I) and re.search(r"\d",p):n+=2
        if re.search(r"\b(?:landing|landed|land)\b",q,re.I) and re.search(r"\bland(?:ed|ing)?\b",low):n+=3
        if len(p.split())<8:n-=3
        if not overlap:n-=5
        return n
    ranked=sorted(dict.fromkeys(units),key=score,reverse=True)
    return [p for p in ranked if score(p)>0][:3]

def search_sources(q,allowed,limit,trace):
    docs=[]
    if not allowed():return docs
    if os.getenv("SIMON_SEARXNG_URL"):
        try:
            trace("simple_search","SearXNG",q)
            hits=websearch(q)
            for d in hits:trace("simple_hit",d["title"],d.get("url",""))
            # Keep relevance (search ordering) as primary; credibility is a small tie breaker.
            ranked=sorted(enumerate(hits),key=lambda x:x[0]-.35*source_weight(x[1]))
            chosen=[];seen=set()
            for _,d in ranked:
                h=publisher(d)
                if source_weight(d)==0 or h in seen or h=="wikipedia.org":continue
                seen.add(h);chosen.append(d)
                if len(chosen)>=max(1,limit-1):break
            def fetch(d):
                if not allowed():return None
                try:
                    text=read_page(d["url"],allowed)
                    if len(text)<80:return None
                    trace("simple_read",d["title"],str(len(text))+" chars")
                    return {**d,"text":text,"provider":"Web page"}
                except Exception as exc:
                    # Expose only bounded safe reader error messages.
                    detail=str(exc)[:160] if isinstance(exc,ValueError) else error_detail(exc)
                    trace("simple_read_failed",d["title"],detail)
                    return None
            with ThreadPoolExecutor(max_workers=4) as pool:
                docs.extend(d for d in pool.map(fetch,chosen) if d)
        except Exception as exc:trace("simple_search_failed","SearXNG",error_detail(exc))
    if allowed():
        try:
            subject=public_queries(q)[0]
            trace("simple_search","Wikipedia",subject)
            wiki=wikipedia(subject,3)
            if wiki:docs.insert(0,wiki[0])
            if not os.getenv("SIMON_SEARXNG_URL"):docs.extend(wiki[1:])
        except Exception as exc:trace("simple_search_failed","Wikipedia",error_detail(exc))
    return docs[:limit]

def normalize(s):
    s=re.sub(r"(?<=\d)[, ](?=\d{3}\b)","",s.lower())
    return " ".join(re.findall(r"\w+|[.]",s))

def choose_passages(q,doc,generate,trace):
    body=doc.get("body") or doc.get("text") or doc.get("excerpt","")
    candidates=passages(q,body)
    if not candidates:return []
    context="\n".join(candidates)[:1700]
    trace("simple_candidates",doc["title"],context)
    # Plain prose, not JSON or a yes/no response. Model output is advisory only.
    try:
        raw=generate("Question: "+q+"\nCopy the useful sentence or phrase from the information. Focus on the requested fact. If unrelated, say unrelated.",[],context).strip()
        trace("simple_extractor",doc["title"],raw)
    except Exception as exc:
        raw="";trace("simple_extract_failed",doc["title"],error_detail(exc))
    # Always use original text as evidence. A malformed extraction cannot delete it.
    # Use overlapping content to choose a passage; preserve a second ranked passage if useful.
    rn=normalize(raw);rw=set(terms(raw))
    def match(p):
        pn=normalize(p);pw=set(terms(p))
        return (int(bool(rn and len(rn)>12 and rn in pn)),len(rw&pw)/max(1,len(rw)))
    best=max(candidates,key=match) if raw and raw.lower().strip(".!")!="unrelated" else candidates[0]
    if best!=candidates[0] and match(best)[1]<.35:best=candidates[0]
    selected=[best]
    if best!=candidates[0]:selected.append(candidates[0])
    elif len(candidates)>1:selected.append(candidates[1])
    trace("simple_selected",doc["title"],"\n".join(selected))
    return selected

def research_simple(question,public_question,local_docs,generate,allowed,mode="adaptive",trace=lambda *a:None,limit=5,rounds=2,search=search_sources):
    limit=min(limit,3 if mode=="fast" else 10 if mode=="deep" else 5)
    rounds=1 if mode=="fast" else min(rounds,3)
    collected=[];evidence=[];seen=set()
    def analyze(docs):
        for d in docs:
            if len(evidence)>=limit:break
            key=d.get("url") or d.get("id") or d["title"]
            if key in seen:continue
            seen.add(key)
            # Do not resurrect irrelevant cached namesakes or social posts.
            if source_weight(d)==0:continue
            p=choose_passages(question,d,generate,trace)
            if p:evidence.append({**d,"text":"\n".join(p)})
    # Local knowledge takes precedence only when title/body share meaningful query terms.
    query_terms=set(terms(question))
    manuals=[d for d in local_docs if d.get("provider")=="manual" and query_terms&set(terms(d["title"])) and len(query_terms&set(terms(d.get("body",""))+terms(d["title"])))>=min(2,len(query_terms))]
    analyze(manuals[:2])
    if not evidence and allowed():
        q=public_query(public_question)
        for i in range(rounds):
            if not allowed():break
            query=q if i==0 else (q.rstrip("?")+" facts")[:240]
            if i:trace("simple_retry","retrieval",query)
            docs=search(query,allowed,limit,trace);collected.extend(docs)
            analyze(docs)
            if len(evidence)>=2 or (evidence and not os.getenv("SIMON_SEARXNG_URL")):break
    if not evidence:
        # Offline cache only; strict title overlap and no social sources.
        cache=[d for d in local_docs if d.get("provider")!="manual" and source_weight(d)>0 and len(query_terms&set(terms(d["title"])))>=min(2,len(query_terms))]
        analyze(cache[:2])
    if not evidence:return "I couldn't find relevant information to answer that question.","no_evidence",[],collected
    # Budget by source so one long article cannot crowd out the others.
    chosen=evidence[:5]
    budget=max(220,1900//len(chosen))
    context="\n\n".join("Source "+str(i+1)+": "+d["title"][:85]+"\n"+d["text"][:budget] for i,d in enumerate(chosen))
    trace("simple_answer_context","agent",context)
    answer=generate("Answer the question using the information provided. Give a direct, natural answer. If sources disagree, acknowledge that. Do not add unsupported details, dates or unit conversions. If the information does not answer the question, say you cannot determine it.\nQuestion: "+question,[],context).strip()
    trace("simple_answer","agent",answer)
    # This is only a numeric presence check, not full semantic verification.
    if answer and not re.search(r"\b(?:cannot determine|can't determine|not enough information|insufficient information|no information)\b",answer,re.I) and numeric_claims(answer,context):
        return answer,"source_based",source_info(chosen),collected
    trace("simple_grounding","agent","Answer uncertain or contains unsupported numbers")
    return "I found these passages, but couldn't confirm a direct answer:\n\n"+"\n\n".join(d["title"]+": "+d["text"][:450] for d in chosen[:2]),"evidence_only",source_info(chosen[:2]),collected
