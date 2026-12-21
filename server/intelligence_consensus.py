"""Evidence-first QA. No unconditional second model call. Heuristics, not proof."""
import json,re,time
from decimal import Decimal
from collections import defaultdict
from .intelligence_adaptive import plan,rank_passages,validate_answer,NUMBER,CUES
from .intelligence_simple import search_sources,public_query,publisher
from .knowledge import terms
from .agent import source_info,error_detail
from .intelligence_v3 import source_weight

STOP=set("from between came out does use are was were is the of in a an and to what which how who when".split())
UNITS=r"(?:kilomet(?:er|re)s? per second|met(?:er|re)s? per second|km/s|m/s|m[⋅· ]s[−-]1|kilomet(?:er|re)s?|met(?:er|re)s?|miles?|feet|foot|mph|km|mi|ft|m)"
FACT=re.compile(r"("+NUMBER+r")\s*("+UNITS+r")(?![\w/])",re.I)
def tokens(s):
    return set(re.findall(r"[a-z0-9]+",s.lower()))-STOP
def spec_for(q):
    s=plan(q)
    if s["kind"]=="list":
        s["subject"]=re.sub(r"^(?:what|which|list|name|give me)\s+","",s["question"],flags=re.I)
    s["terms"]=sorted(tokens(s["subject"]))
    return s
def refine(q,attempt):
    # Preserve the entire original public question; never include private history.
    return (public_query(q).rstrip("?.!")+(" reference facts" if attempt==1 else " authoritative reference"))[:240]
def measure(text,prop):
    out=[]
    for m in FACT.finditer(text):
        n=Decimal(re.sub(r"[, \u202f]","",m[1]));u=m[2].lower()
        speed="per second" in u or "/s" in u or "s−1" in u or "s-1" in u or u=="mph"
        if speed!=(prop=="speed"):continue
        if u.startswith(("km","kilomet")):factor=Decimal(1000)
        elif u in ("mi","mile","miles"):factor=Decimal("1609.344")
        elif u in ("ft","feet","foot"):factor=Decimal("0.3048")
        elif u=="mph":factor=Decimal("0.44704")
        else:factor=Decimal(1)
        out.append((n*factor,m[0]))
    return out
def adjusted(spec,docs,trace):
    raw=rank_passages(spec,docs)
    wanted=set(spec["terms"]);p=spec["property"]
    for c in raw:
        s=c["text"];low=s.lower();title=docs[c["doc"]]["title"]
        if not wanted&tokens(s+" "+title):c["score"]-=20
        if len(s.split())<5 and not re.search(r"\d",s):c["score"]-=10
        if s.casefold()==title.casefold():c["score"]-=8
        if p=="distance":
            if re.search(r"\b(?:average|mean|averaging)\b",low):c["score"]+=5
            if re.search(r"\b(?:closest|farthest|furthest|radius|diameter|circumference|perigee|apogee|per second)\b",low):c["score"]-=9
        if p=="height" and re.search(r"\b(?:base camp|death zone|plateau|trek)\b",low):c["score"]-=9
        if p=="speed" and re.search(r"\b(?:historical|imply|implied|lower than|measurement error)\b",low):c["score"]-=7
        if p=="author":
            if re.search(r"\b(?:screenplay|screenplays|directed by|film series)\b",low):c["score"]-=9
            if re.search(r"\b(?:novel|book|written by|wrote|authored)\b",low):c["score"]+=3
        if spec["kind"]=="list":
            if re.search(r"\b(?:ranked by|welcome to|continue on|best movies of)\b",low) and len(s.split())<18:c["score"]-=8
            if re.search(r"\b(?:films? such as|including|released|science fiction|box office)\b",low) and len(s.split())>8:c["score"]+=3
        if spec["kind"]=="description" and re.search(r"\b(?:photo is|photo credit|reportedly|speculative|popular culture)\b",low):c["score"]-=6
    # Keep strongest candidates, never rotate away from them.
    ranked=sorted((c for c in raw if c["score"]>0),key=lambda c:c["score"],reverse=True)
    for c in ranked[:16]:trace("consensus_rank",docs[c["doc"]]["title"],f"{c['id']} {c['score']:.2f} | {c['text']}")
    return ranked
def context_for(ranked,docs,budget=2200):
    selected=[];used=defaultdict(int)
    # Diversity is a soft penalty, not a reason to skip the highest-ranked fact.
    remaining=list(ranked)
    while remaining and len(selected)<8:
        c=max(remaining,key=lambda x:x["score"]-2*used[x["doc"]]);remaining.remove(c)
        line=f"{c['id']} | {docs[c['doc']]['title'][:85]}: {c['text']}"
        if len(line)>budget:continue
        selected.append((c,line));budget-=len(line)+2;used[c["doc"]]+=1
    return selected
def consensus(spec,ranked,docs):
    if spec["kind"]!="measurement":return None
    p=spec["property"];wanted=set(spec["terms"])
    # Narrow direct-answer clauses only. Do not treat any number on a page as evidence.
    groups=[]
    for c in ranked:
        s=c["text"];low=s.lower();d=docs[c["doc"]]
        if c["score"]<9 or not re.search(CUES[p],s,re.I):continue
        if len(wanted&tokens(s+" "+d["title"]))<len(wanted):continue
        if p=="distance" and (not re.search(r"\b(?:average|mean|averaging)\b",low) or re.search(r"\b(?:closest|farthest|furthest|radius|diameter|circumference|per second)\b",low)):continue
        if p=="height" and re.search(r"\b(?:base camp|death zone|plateau|trek|rise|difference|lower than)\b",low):continue
        if p=="speed" and re.search(r"\b(?:imply|implied|lower than|historical|material|glass|water)\b",low):continue
        values=measure(s,p)
        if not values:continue
        # Reject mixed quantities rather than guessing which number answers the question.
        n,display=values[0]
        if n<=0 or any(abs(v-n)>abs(n)*Decimal(".002") for v,_ in values[1:]):continue
        host=publisher(d) if d.get("url") else ""
        if not host:continue
        group=next((g for g in groups if abs(g["n"]-n)<=abs(n)*Decimal(".0005")),None)
        if group is None:group={"n":n,"items":{}};groups.append(group)
        group["items"].setdefault(host,(c,display))
    if not groups:return None
    groups.sort(key=lambda g:len(g["items"]),reverse=True)
    g=groups[0]
    if len(g["items"])<2 or (len(groups)>1 and len(groups[1]["items"])>=2):return None
    # Prefer verbatim SI value when present, not generated conversions.
    items=list(g["items"].values())
    candidates=[]
    for c,_ in items:
        for v,label in measure(c["text"],p):
            if abs(v-g["n"])<=abs(g["n"])*Decimal(".0005"):candidates.append((c,label))
    best=max(candidates,key=lambda x:(bool(re.search(r"(?:km|kilomet|met(?:er|re)|m/s|m[⋅·])",x[1],re.I)),x[0]["score"]))
    # Use an attributed source sentence to retain its qualifier and avoid invented wording.
    c,label=best
    return c["text"],[x[0]["doc"] for x in items],{"value":label,"publishers":list(g["items"])}
def normalized_numeric(s):
    return re.sub(r"(?<=\d)[,\u202f ](?=\d{3}\b)","",s)
def check(answer,chosen,spec):
    # List numbering is formatting, not a factual numeric claim.
    a=re.sub(r"(?m)^\s*\d+[.)]\s*","",answer) if spec["kind"]=="list" else answer
    normalized=[({**c,"text":normalized_numeric(c["text"])},line) for c,line in chosen]
    return validate_answer(normalized_numeric(a),normalized,spec)
def research_consensus(question,public_question,local_docs,generate,allowed,mode="adaptive",trace=lambda *a:None,limit=5,rounds=2,search=search_sources):
    spec=spec_for(question);trace("consensus_plan","question",json.dumps(spec))
    docs=[];seen=set();collected=[];start=time.monotonic();wanted=set(spec["terms"])
    def add(items):
        for d in items:
            key=d.get("url") or d.get("id") or d.get("title")
            if key and key not in seen and source_weight(d)>0:seen.add(key);docs.append(d)
    add([d for d in local_docs if d.get("provider")=="manual" and wanted&tokens(d["title"]) and len(wanted&tokens(d["title"]+" "+(d.get("body") or d.get("text") or "")))>=min(2,len(wanted))][:3])
    private=bool(docs);chosen=[]
    limit=min(limit,3 if mode=="fast" else 10 if mode=="deep" else 5)
    for attempt in range(1 if mode=="fast" else max(1,min(rounds,3))):
        if attempt and time.monotonic()-start>15:break
        if not private and allowed():
            q=public_query(public_question) if not attempt else refine(public_question,attempt)
            trace("consensus_search","public",q)
            try:
                hits=search(q,allowed,limit,trace);collected.extend(hits);add(hits)
            except Exception as exc:trace("consensus_search_failed","provider",error_detail(exc))
        if not docs:add([d for d in local_docs if d.get("provider")!="manual" and len(wanted&tokens(d["title"]))>=min(2,len(wanted))][:3])
        ranked=adjusted(spec,docs,trace)
        # Store bounded ranked evidence in existing inspection export for offline replay.
        trace("consensus_replay","evidence",json.dumps({"question":question,"spec":spec,"ranked":ranked[:16],"docs":[{k:d.get(k,"") for k in ("title","url","provider")} for d in docs]},ensure_ascii=False))
        direct=consensus(spec,ranked,docs)
        if direct:
            answer,ids,detail=direct;trace("consensus_agreement","python",json.dumps(detail))
            return answer,"source_extracted",source_info([docs[i] for i in dict.fromkeys(ids)]),collected
        chosen=context_for(ranked,docs)
        if not chosen:continue
        context="\n".join(line for _,line in chosen);trace("consensus_context","agent",context)
        instruction="Answer only the exact question in one short sentence, using the evidence. Do not add background, other numbers, or related facts. If unsupported, say cannot determine."
        if spec["kind"]=="list":instruction="Give a short comma-separated list of distinct examples explicitly supported by the evidence. No numbering, explanations, or repeated items. If none, say cannot determine."
        try:
            answer=generate(instruction+"\nQuestion: "+question,[],context).strip()
            trace("consensus_draft","agent",answer)
            if check(answer,chosen,spec):
                # Numeric presence is not semantic proof; label honestly.
                # Deep mode asks for review, but a rejection triggers a focused rewrite.
                if mode=="deep":
                    review=generate("Identify a specific unsupported claim or wrong relationship in this answer. If none, reply OK. Question: "+question+"\nAnswer: "+answer,[],context).strip()
                    trace("consensus_review","agent",review)
                    if review.upper().rstrip(".!")!="OK":
                        answer=generate(instruction+"\nCorrect any unsupported details in this draft: "+answer+"\nQuestion: "+question,[],context).strip()
                        if not check(answer,chosen,spec):continue
                ids=list(dict.fromkeys(c["doc"] for c,_ in chosen))
                return answer,"source_based",source_info([docs[i] for i in ids]),collected
            trace("consensus_retry","validation","Unsupported numerical claim or missing answer")
        except Exception as exc:trace("consensus_model_failed","agent",error_detail(exc))
    if chosen:
        ids=list(dict.fromkeys(c["doc"] for c,_ in chosen))
        return "I couldn't confirm a direct answer. The most relevant passage I found is: "+chosen[0][0]["text"],"evidence_only",source_info([docs[i] for i in ids]),collected
    return "I couldn't find enough relevant evidence to answer that question.","no_evidence",[],collected
