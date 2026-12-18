"""Structured evidence engine; conservative relationship-specific extraction."""
import json,re,time
from collections import defaultdict
from .intelligence_consensus import spec_for,tokens,refine,adjusted,context_for,consensus,check
from .intelligence_adaptive import sentences
from .intelligence_simple import search_sources,public_query,publisher
from .intelligence_v3 import source_weight
from .agent import source_info,error_detail
from .knowledge import wikipedia

ALIASES={"gpu":{"graphics","graphics card","vram","nvidia","radeon","geforce","gtx","rtx"},
         "cpu":{"processor","central processing unit","ryzen","phenom","intel"},
         "ram":{"memory","system memory"},"storage":{"ssd","hdd","disk","drive"}}
PERSON=r"(?:[A-Z]\.\s*){1,4}[A-Z][a-z]+(?:[-'][A-Z]?[a-z]+)?|[A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3}"
NUMWORDS="zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()
COUNT=r"(?:\d+|"+"|".join(NUMWORDS)+r")"
MONTHS="January February March April May June July August September October November December".split()
DATE=r"(?:\b(?:"+"|".join(MONTHS)+r")\s+\d{1,2},?\s+\d{4}\b|\b\d{1,2}\s+(?:"+"|".join(MONTHS)+r")\s+\d{4}\b)"
def structured_spec(q):
    s=spec_for(q)
    if s["property"]=="author":
        s["work_type"]="screenplay" if re.search(r"\b(?:screenplay|screenwriter|script)\b",q,re.I) else "original work"
    return s
def manual_match(spec,d):
    if d.get("provider")!="manual":return False
    title=tokens(d["title"]);body=tokens(d.get("body") or d.get("text") or "")
    wanted=set(spec["terms"])
    expanded=set(title|body)
    for key,aliases in ALIASES.items():
        if any(tokens(alias)<=expanded for alias in aliases):expanded.add(key)
    # Require a title anchor and two meaningful matches, not a single generic word.
    return bool(wanted&title) and len(wanted&expanded)>=min(2,len(wanted))
def search_question(q,attempt):
    p=structured_spec(public_query(q))
    if p["property"]=="author" and p.get("work_type")=="original work":
        return (public_query(q).rstrip("?.!")+" original author"+(" book or original work" if attempt else ""))[:240]
    return public_query(q) if not attempt else refine(q,attempt)
def author_values(spec,text):
    subject=re.escape(spec["subject"].strip())
    # Exact work title and authorship syntax in the same clause.
    if not re.search(subject,text,re.I):return []
    patterns=[
      subject+r".{0,100}?\b(?:written|authored|composed) by\s+("+PERSON+r")",
      r"("+PERSON+r")[’']s\s+(?:\d{4}\s+)?(?:novel|book|play|poem|story)\s+[\"“]?"+subject,
      r"("+PERSON+r")\s+(?:wrote|authored|composed)\s+[\"“]?"+subject,
      subject+r".{0,80}?\b(?:novel|book|play|poem|story)\s+by\s+("+PERSON+r")",
    ]
    if spec.get("work_type")=="original work" and re.search(r"\b(?:screenplay|screenplays|screenwriters)\b",text,re.I):return []
    return [m[1].strip() for pat in patterns if (m:=re.search(pat,text))]
def structured_rank(spec,docs,trace):
    ranked=adjusted(spec,docs,lambda *a:None)
    if spec["property"]=="author":
        for c in ranked:
            if author_values(spec,c["text"]):c["score"]+=12
            elif spec.get("work_type")=="original work" and re.search(r"\b(?:screenplays?|directed by|film series|films take place)\b",c["text"],re.I):c["score"]-=20
    if spec["kind"]=="list":
        # Revisit all source blocks before the old per-publisher cap, favor item-bearing text.
        wanted=set(spec["terms"])
        for i,d in enumerate(docs):
            title=d["title"];body=d.get("body") or d.get("text") or ""
            if not wanted&tokens(title):continue
            for j,line in enumerate(sentences(body)):
                if j>=500:break
                if re.search(r"\b(?:ranging from|examples include|such as|including)\b",line,re.I) and len(line.split())<45:
                    ranked.append({"doc":i,"text":line,"context":line,"score":20,"id":f"L{i}_{j}"})
                elif re.match(r"^\s*(?:\d+[.)]\s+)?[^|]{2,90}\s*\(\d{4}\)",line) and len(line.split())<22:
                    ranked.append({"doc":i,"text":line,"context":line,"score":17,"id":f"L{i}_{j}"})
        for c in ranked:
            if re.search(r"\b(?:what follows|welcome to|continue on|ranked by|it seems like)\b",c["text"],re.I):c["score"]-=15
    seen=set();out=[]
    for c in sorted(ranked,key=lambda c:c["score"],reverse=True):
        key=(c["doc"],c["text"])
        if c["score"]<=0 or key in seen:continue
        seen.add(key);out.append(c)
        if len(out)>=32:break
    for c in out[:16]:trace("structured_rank",docs[c["doc"]]["title"],f"{c['id']} {c['score']:.2f} | {c['text']}")
    return out
def direct_candidates(spec,ranked,docs):
    kind=spec["kind"];groups=defaultdict(dict)
    for c in ranked:
        if c["score"]<9:continue
        text=c["text"];d=docs[c["doc"]];host=publisher(d) if d.get("url") else ""
        if not host:continue
        vals=[]
        if spec["property"]=="author":vals=author_values(spec,text)
        elif kind=="count":
            # Match number immediately before the requested noun, not a related subtype.
            noun=re.match(r"how many\s+([a-z]+)",spec["question"],re.I)
            if not noun:continue
            wanted=set(spec["terms"])-{noun[1].lower()}
            if not wanted<=tokens(text):continue
            if re.search(r"\b(?:formerly|previously|used to|by \d{4}|from \w+ to)\b",text,re.I):continue
            matches=re.findall(r"\b("+COUNT+r")\s+"+re.escape(noun[1])+r"\b",text,re.I)
            vals=[str(NUMWORDS.index(v.lower())) if v.lower() in NUMWORDS else v for v in matches]
        elif kind=="date":
            # Only a full date coupled to the requested event in the same sentence.
            wanted=set(spec["terms"])-{"first","last"}
            if len(wanted&tokens(text))<len(wanted):continue
            if re.search(r"\b(?:before|after|earlier|later|anniversary|celebrat\w*)\b",text,re.I):continue
            vals=re.findall(DATE,text,re.I)
        for value in set(vals):
            key=re.sub(r"[\s,.]+","",value.casefold())
            groups[key].setdefault(host,(c,value))
    return groups
def structured_direct(spec,ranked,docs):
    groups=direct_candidates(spec,ranked,docs)
    if not groups:return None
    ordered=sorted(groups.values(),key=len,reverse=True);best=ordered[0]
    if len(best)<2 or len(ordered)>1:return None
    c,v=next(iter(best.values()))
    if spec["property"]=="author":answer=spec["subject"]+" was written by "+v+"."
    elif spec["kind"]=="count":answer=c["text"]
    else:answer=c["text"]
    return answer,[x[0]["doc"] for x in best.values()],{"value":v,"publishers":list(best)}
def structured_check(answer,chosen,spec):
    if not check(answer,chosen,spec):return False
    evidence="\n".join(c["text"] for c,_ in chosen)
    if spec["property"]=="author":
        if spec.get("work_type")=="original work" and re.search(r"\b(?:screenplays?|screenwriters?|directed by)\b",answer,re.I):return False
        candidates=[v for c,_ in chosen for v in author_values(spec,c["text"])]
        if candidates and not any(v.casefold() in answer.casefold() for v in candidates):return False
        # Prefer exact extracted authorship; otherwise require a focused retry rather than a guess.
        if not candidates:return False
    if spec["kind"]=="list":
        items=[x.strip(" .\n") for x in answer.split(";") if x.strip()]
        if len(set(x.casefold() for x in items))<3:return False
        if any(x.casefold() not in evidence.casefold() or len(x)>100 or ":" in x for x in items):return False
    return True

def structured_search(q,allowed,limit,trace):
    docs=search_sources(q,allowed,limit,trace)
    spec=structured_spec(q)
    # Search query may carry our author qualifier; retrieve exact title alternatives.
    m=re.match(r"who (?:wrote|authored) (.+?) original author",q,re.I)
    if m and allowed():
        try:
            hits=wikipedia(m[1],3)
            exact=[d for d in hits if d["title"].casefold()==m[1].casefold()]
            if exact:docs=exact+docs
        except Exception as exc:trace("structured_entity_failed","Wikipedia",error_detail(exc))
    seen=set();out=[]
    for d in docs:
        key=d.get("url") or d["title"]
        if key not in seen:seen.add(key);out.append(d)
    return out[:limit]

def research_structured(question,public_question,local_docs,generate,allowed,mode="adaptive",trace=lambda *a:None,limit=5,rounds=2,search=structured_search,snapshot=lambda data:None):
    spec=structured_spec(question);trace("structured_plan","question",json.dumps(spec))
    docs=[];seen=set();collected=[];start=time.monotonic();wanted=set(spec["terms"])
    def add(items):
        for d in items:
            key=d.get("url") or d.get("id") or d.get("title")
            if key and key not in seen and source_weight(d)>0:seen.add(key);docs.append(d)
    add([d for d in local_docs if manual_match(spec,d)][:3])
    private=bool(docs);chosen=[]
    limit=min(limit,3 if mode=="fast" else 10 if mode=="deep" else 5)
    for attempt in range(1 if mode=="fast" else max(1,min(rounds,3))):
        if attempt and time.monotonic()-start>15:break
        if not private and allowed():
            q=search_question(public_question,attempt)
            trace("consensus_search","public",q)
            try:
                hits=search(q,allowed,limit,trace);collected.extend(hits);add(hits)
            except Exception as exc:trace("consensus_search_failed","provider",error_detail(exc))
        if not docs:add([d for d in local_docs if d.get("provider")!="manual" and len(wanted&tokens(d["title"]))>=min(2,len(wanted))][:3])
        ranked=structured_rank(spec,docs,trace)
        snapshot({"question":question,"spec":spec,"ranked":ranked[:24],"docs":[{k:d.get(k,"") for k in ("title","url","provider")} for d in docs]})
        direct=structured_direct(spec,ranked,docs)
        if direct is None and spec["kind"]=="measurement":direct=consensus(spec,ranked,docs)
        if direct:
            answer,ids,detail=direct;trace("consensus_agreement","python",json.dumps(detail))
            return answer,"source_extracted",source_info([docs[i] for i in dict.fromkeys(ids)]),collected
        chosen=context_for(ranked,docs)
        if not chosen:continue
        context="\n".join(line for _,line in chosen);trace("consensus_context","agent",context)
        instruction="Answer only the exact question in one short sentence, using the evidence. Do not add background, other numbers, or related facts. If unsupported, say cannot determine."
        if spec["kind"]=="list":instruction="Give 3 to 6 distinct item names explicitly supported by evidence. Separate names with semicolons. No publisher names, headings or explanations. If fewer are supported, say cannot determine."
        try:
            answer=generate(instruction+"\nQuestion: "+question,[],context).strip()
            trace("structured_draft","agent",answer)
            if structured_check(answer,chosen,spec):
                # Numeric presence is not semantic proof; label honestly.
                # Deep mode asks for review, but a rejection triggers a focused rewrite.
                if mode=="deep":
                    review=generate("Identify a specific unsupported claim or wrong relationship in this answer. If none, reply OK. Question: "+question+"\nAnswer: "+answer,[],context).strip()
                    trace("consensus_review","agent",review)
                    if review.upper().rstrip(".!")!="OK":
                        answer=generate(instruction+"\nCorrect any unsupported details in this draft: "+answer+"\nQuestion: "+question,[],context).strip()
                        if not structured_check(answer,chosen,spec):continue
                ids=list(dict.fromkeys(c["doc"] for c,_ in chosen))
                return answer,"source_based",source_info([docs[i] for i in ids]),collected
            trace("consensus_retry","validation","Unsupported numerical claim or missing answer")
        except Exception as exc:trace("consensus_model_failed","agent",error_detail(exc))
    if chosen:
        ids=list(dict.fromkeys(c["doc"] for c,_ in chosen))
        return "I couldn't confirm a direct answer. The most relevant passage I found is: "+chosen[0][0]["text"],"evidence_only",source_info([docs[i] for i in ids]),collected
    return "I couldn't find enough relevant evidence to answer that question.","no_evidence",[],collected
