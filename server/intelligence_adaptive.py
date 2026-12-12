"""Bounded answer-aware retrieval. Public search receives only the current input."""
import re, json, math, time
from collections import Counter
from .knowledge import terms
from .retrieval import bm25
from .intelligence_simple import search_sources, public_query, publisher
from .intelligence_v3 import source_weight
from .agent import source_info, error_detail
from .evidence import numeric_claims

NUMBER=r"(?<!\w)[+-]?\d+(?:[,\u202f ]\d{3})*(?:\.\d+)?"
MONTH=r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\b"
CUES={
 "height":r"\b(?:height|elevation|tall|high|summit|above sea level)\b",
 "distance":r"\b(?:distance|away|apart|average|between)\b",
 "speed":r"\b(?:speed|velocity|per second)\b",
 "count":r"\b(?:number|total|count|one|two|three|four|five|six|seven|eight|nine|ten)\b",
 "date":r"\b(?:occurred|happened|landed|founded|born|died|released|signed|opened|began|ended)\b",
 "author":r"\b(?:wrote|written|author|novel by|book by|authored)\b",
 "identity":r"\b(?:was|is|served as|became|known for)\b",
 "list":r"\b(?:examples|released|films|movies|titles|include|including)\b",
}
def plan(q):
    s=q.strip().rstrip("?.!"); low=s.lower()
    kind="description"; prop="identity"; subject=s
    rules=[
      (r"how (?:tall|high) (?:is|was|are|were) (.+)", "measurement","height"),
      (r"how far (?:is|was|are|were) (.+)", "measurement","distance"),
      (r"what (?:is|was) the (?:average )?distance (?:between|from) (.+)", "measurement","distance"),
      (r"what (?:is|was) the speed of (.+)", "measurement","speed"),
      (r"how (?:fast) (?:is|was|does|can) (.+)", "measurement","speed"),
      (r"how many (.+)", "count","count"),
      (r"when (.+)", "date","date"),
      (r"who (?:wrote|authored) (.+)", "name","author"),
      (r"who (?:was|is) (.+)", "name","identity"),
      (r"(?:what|which) (?:movies|films|books|songs|countries|cities|examples) (.+)", "list","list"),
      (r"(?:list|name|give me) (.+)", "list","list"),
      (r"(?:why|how does|how do|explain) (.+)", "explanation","identity"),
    ]
    for pattern,k,p in rules:
        m=re.fullmatch(pattern,s,re.I)
        if m:
            kind,prop,subject=k,p,m[1];break
    if kind=="name" and prop=="identity" and not re.search(r"\b(?:first|last|current|president|ceo|founder|inventor|leader|king|queen|prime minister)\b",subject,re.I):
        kind="description"
    if kind=="description" and s.lower().startswith(("what is ","what was ")):
        subject=re.sub(r"^what (?:is|was) (?:the )?","",s,flags=re.I)
    return {"kind":kind,"property":prop,"subject":subject,"terms":terms(subject),"question":s}

def sentences(body):
    # Split after the period, not before it; protect initials and abbreviations.
    protected=re.sub(r"\b(?:[A-Z]|Mr|Mrs|Ms|Dr|Prof|St|vs|etc)\.(?=\s)",lambda m:m.group().replace(".","\ue000"),body[:50000])
    blocks=re.split(r"\n+|(?<=[.!?])\s+(?=[A-Z0-9])",protected)
    out=[]
    for b in blocks:
        b=" ".join(b.replace("\ue000",".").split())
        if not b or re.match(r"^(?:skip to|cookie settings|subscribe|sign in|related articles|advertisement|share this|newsletter|table of contents|navigate to)\b",b,re.I):continue
        words=b.split()
        if len(words)>100:
            out.extend(" ".join(words[i:i+85]) for i in range(0,len(words),65))
        else:out.append(b)
    return out

def value_signal(text, spec):
    k,p=spec["kind"],spec["property"]
    if k=="measurement":
        units={"height":r"(?:m\b|met(?:er|re)s?\b|feet\b|ft\b|km\b|kilomet(?:er|re)s?\b)",
               "distance":r"(?:km\b|kilomet(?:er|re)s?\b|mi\b|miles?\b|met(?:er|re)s?\b|m\b)",
               "speed":r"(?:m/s\b|km/s\b|mph\b|m[·⋅ ]s[−-]1|met(?:er|re)s? per second|kilomet(?:er|re)s? per second)"}
        return bool(re.search(NUMBER+r"\s*"+units.get(p,r"\w+"),text,re.I))
    if k=="date":return bool(re.search(MONTH,text,re.I) and re.search(r"\b\d{1,2}\b",text) or re.search(r"\b\d{4}\b",text))
    if k=="count":return bool(re.search(NUMBER+r"|\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\b",text,re.I))
    if k=="name":return bool(re.search(r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+|\b(?:[A-Z]\.\s*){1,4}[A-Z][a-z]+",text))
    return True

def rank_passages(spec,docs,trace=lambda *a:None):
    candidates=[]
    wanted=set(spec["terms"])
    # Preserve narrow answer-bearing sentences with their immediate context.
    for i,d in enumerate(docs):
        if not d.get("title") or source_weight(d)==0:continue
        body=d.get("body") or d.get("text") or d.get("excerpt","")
        parts=sentences(body)
        title_terms=set(terms(d["title"]))
        for j,s in enumerate(parts):
            if len(s)<12:continue
            context=" ".join(parts[max(0,j-1):j+2])
            if len(context)>850:context=s
            words=set(terms(s)); cw=set(terms(context))
            # terms() is bounded for search; use all passage tokens for overlap.
            words=set(re.findall(r"[a-z0-9]+",s.lower()))
            cw=set(re.findall(r"[a-z0-9]+",context.lower()))
            coverage=len(wanted&words)/max(1,len(wanted))
            nearby=len(wanted&cw)/max(1,len(wanted))
            title_match=len(wanted&title_terms)/max(1,len(wanted))
            cue=bool(re.search(CUES.get(spec["property"],CUES["identity"]),s,re.I))
            shape=value_signal(s,spec)
            if not (coverage or nearby or title_match):continue
            score=4*coverage+1.5*nearby+0.7*title_match+2.5*cue+3*shape
            if spec["kind"] in {"measurement","date","count","name"} and not shape:score-=4
            if cue and shape:score+=2
            if j<4:score+=0.8
            if re.search(r"\b(?:read more|watch now|subscribe|click here|sign up|related posts|image via|table of contents)\b",s,re.I):score-=2
            if spec["property"]=="height" and re.search(r"\b(?:base camp|trek|price|cost|difference|lower than)\b",s,re.I):score-=3
            if spec["property"]=="distance" and re.search(r"\b(?:average|mean)\b",s,re.I):score+=1.5
            if spec["property"]=="distance" and len(wanted)>=2 and coverage<.7:score-=2
            if spec["property"]=="author" and re.search(r"\b(?:screenplay|directed by|film adaptation)\b",s,re.I):score-=1.5
            score+=.25*source_weight(d)
            candidates.append({"doc":i,"text":s,"context":context,"score":score})
    if not candidates:return []
    lexical=bm25(spec["question"],[c["text"] for c in candidates])
    high=max(lexical) or 1
    for c,l in zip(candidates,lexical):c["score"]+=2*l/high
    candidates.sort(key=lambda c:c["score"],reverse=True)
    # Limit repeated publishers without sacrificing the best overall passage.
    chosen=[];counts=Counter();seen=set()
    for c in candidates:
        d=docs[c["doc"]]; key=publisher(d) if d.get("url") else str(c["doc"])
        normalized=" ".join(c["text"].lower().split())
        if normalized in seen or counts[key]>=4:continue
        seen.add(normalized);counts[key]+=1
        c["id"]="P"+str(len(chosen)+1);chosen.append(c)
        trace("adaptive_rank",d["title"],f"{c['id']} score={c['score']:.2f} | {c['text']}")
        if len(chosen)>=24:break
    return chosen

def evidence_context(ranked,docs,offset=0,budget=2200):
    chosen=[];used=set();remaining=budget
    pool=ranked[offset:]+ranked[:offset]
    for c in pool:
        key=c["doc"]
        if key in used and len(chosen)<3 and any(x["doc"] not in used for x in pool):continue
        d=docs[key]
        line=f"{c['id']} | {d['title'][:85]}: {c['text']}"
        if len(line)>remaining:continue
        chosen.append((c,line));used.add(key);remaining-=len(line)+2
        if len(chosen)>=8:break
    return chosen

def parse_extraction(raw,chosen):
    # IDs must refer to supplied evidence and exact quotes must be contiguous.
    try:
        data=json.loads(raw.strip())
        if not isinstance(data,list):return []
    except (ValueError,TypeError):return []
    index={c["id"]:c for c,_ in chosen};out=[]
    for item in data[:8]:
        if not isinstance(item,dict):continue
        c=index.get(item.get("id")); value=item.get("value"); quote=item.get("quote")
        if not c or not isinstance(value,str) or not isinstance(quote,str):continue
        value=value.strip();quote=quote.strip()
        norm=lambda s:" ".join(s.casefold().split())
        if not value or len(value)>180 or len(quote)<8 or norm(quote) not in norm(c["text"]) or norm(value) not in norm(quote):continue
        out.append({"id":c["id"],"value":value,"quote":quote,"doc":c["doc"]})
    return out

def validate_answer(answer,chosen,spec):
    if not answer or re.search(r"\b(?:cannot determine|can't determine|not enough information|insufficient information|no information|no_answer)\b",answer,re.I):return False
    evidence="\n".join(c["text"] for c,_ in chosen)
    if not numeric_claims(answer,evidence):return False
    if spec["kind"] in {"measurement","date","count"} and not value_signal(answer,spec):return False
    return True

def research_adaptive(question,public_question,local_docs,generate,allowed,mode="adaptive",trace=lambda *a:None,limit=5,rounds=2,search=search_sources):
    spec=plan(question);trace("adaptive_plan","question",json.dumps(spec,ensure_ascii=False))
    public_spec=plan(public_query(public_question))
    limit=min(limit,3 if mode=="fast" else 10 if mode=="deep" else 5)
    attempts=1 if mode=="fast" else max(1,min(rounds,3))
    docs=[];collected=[];seen=set();start=time.monotonic()
    def add(items):
        for d in items:
            key=d.get("url") or d.get("id") or d.get("title")
            if key and key not in seen:seen.add(key);docs.append(d)
    wanted=set(spec["terms"])
    add([d for d in local_docs if d.get("provider")=="manual" and wanted&set(re.findall(r"[a-z0-9]+",(d["title"]+" "+(d.get("body") or d.get("text") or "")).lower()))][:3])
    private=bool(docs)
    fallback=[]
    for attempt in range(attempts):
        if attempt and time.monotonic()-start>22:break
        if not private and allowed():
            q=public_query(public_question)
            if attempt:
                # Never use rewritten history, private evidence, or model output in outbound queries.
                q=(public_spec["subject"]+" "+public_spec["property"]+" "+("official source" if attempt==1 else "reference"))[:240]
            trace("adaptive_search","public",q)
            try:
                hits=search(q,allowed,limit,trace);collected.extend(hits);add(hits)
            except Exception as exc:trace("adaptive_search_failed","provider",error_detail(exc))
        if not docs:
            add([d for d in local_docs if d.get("provider")!="manual" and wanted&set(terms(d["title"]))][:3])
        ranked=rank_passages(spec,docs,trace)
        chosen=evidence_context(ranked,docs,offset=min(attempt*3,max(0,len(ranked)-1)))
        if not chosen:continue
        fallback=chosen
        context="\n".join(line for _,line in chosen)
        trace("adaptive_context","agent",context)
        # Extraction is advisory when a small model cannot reliably produce JSON.
        facts=[]
        if spec["kind"] in {"measurement","date","count","name","list"} and mode!="fast":
            try:
                raw=generate("Extract only facts directly answering the exact question. Return JSON array of objects with id, value, quote. Copy value and quote exactly from the cited passage. Do not select related events, entities or measurements. Question: "+question,[],context)
                facts=parse_extraction(raw,chosen)
                trace("adaptive_extraction","agent",json.dumps(facts,ensure_ascii=False))
            except Exception as exc:trace("adaptive_extraction_failed","agent",error_detail(exc))
        guidance="Give a direct answer in one or two short natural sentences. Use only evidence. Do not add trivia or conversions."
        if spec["kind"]=="list":guidance="Give several distinct examples explicitly supported by evidence, not just one. Do not invent items or imply the list is exhaustive."
        try:
            answer=generate(guidance+" If evidence conflicts or does not answer the exact question, say so. Question: "+question,[],context).strip()
            trace("adaptive_draft","agent",answer)
            if not validate_answer(answer,chosen,spec):
                trace("adaptive_retry","validation","Missing or unsupported values");continue
            # A separate bounded semantic check uses only selected source text.
            verdict=generate("Does the answer directly and completely answer the question, and are all material claims supported by the passages for the exact subject and property? Reject wrong units, dates, relationships, unsupported extra facts, and unresolved conflicts. Reply YES or NO only. Question: "+question+"\nAnswer: "+answer,[],context).strip().upper().rstrip(".!")
            trace("adaptive_verdict","agent",verdict)
            if verdict=="YES":
                ids=list(dict.fromkeys(c["doc"] for c,_ in chosen))
                return answer,"source_checked",source_info([docs[i] for i in ids]),collected
            trace("adaptive_retry","validation","Semantic check rejected answer")
        except Exception as exc:trace("adaptive_model_failed","agent",error_detail(exc))
    if fallback:
        ids=list(dict.fromkeys(c["doc"] for c,_ in fallback))
        return "I found relevant sources, but couldn't confirm a reliable answer.", "evidence_only",source_info([docs[i] for i in ids]),collected
    return "I couldn't find enough relevant evidence to answer that question.","no_evidence",[],collected
