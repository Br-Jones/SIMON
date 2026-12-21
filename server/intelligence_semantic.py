"""Semantic intent and extractive evidence routing. Local heuristics, not a truth oracle."""
import json,re,time
from collections import defaultdict
from .intelligence_structured import (structured_spec,manual_match,structured_rank,structured_direct,
    PERSON,NUMWORDS,source_info,error_detail,source_weight,consensus,context_for,check,tokens,
    search_sources,public_query,publisher,wikipedia,sentences)
from .knowledge import terms

ROLES={"wrote":("author","written","original work"),"authored":("author","written","original work"),
       "composed":("composer","composed","musical composition"),"directed":("director","directed","film"),
       "painted":("painter","painted","painting"),"founded":("founder","founded","organization"),
       "discovered":("discoverer","discovered","discovery"),"invented":("inventor","invented","invention")}
FILLER=set("do does did we you have has had are was were is it its their our the a an of in on for to by from what which who why how name list give me some examples three four five".split())
BAD=r"\b(?:captcha|checking your browser|access denied|enable javascript|verify you are human|just a moment|cloudflare ray id)\b"
def meaningful(s):
    return tokens(s)-FILLER
def semantic_spec(q):
    s=structured_spec(q)
    m=re.fullmatch(r"who\s+("+"|".join(ROLES)+r")\s+(.+)",q.strip().rstrip("?.!"),re.I)
    if m:
        role,verb,typ=ROLES[m[1].lower()]
        subject=m[2];qual=""
        p=re.match(r"^(?:the\s+)?((?:original\s+)?(?:\d{4}\s+)?(?:novel|book|film|movie|play|poem|screenplay|song|musical composition))\s+(.+)$",subject,re.I)
        if p:qual,subject=p.groups()
        if role=="author" and re.search(r"screenplay|script",qual,re.I):typ="screenplay"
        elif role=="author" and re.search(r"novel|book",qual,re.I):typ="book"
        s.update(kind="name",property="author" if role=="author" else "identity",role=role,verb=verb,entity_type=typ,subject=subject,qualifier=qual,terms=sorted(meaningful(subject)))
        s["work_type"]="screenplay" if typ=="screenplay" else "original work"
    elif s["kind"]=="explanation":
        subject=re.sub(r"^(?:do|does|did|is|are|was|were)\s+","",s["subject"],flags=re.I)
        s["terms"]=sorted(meaningful(subject))
    elif s["kind"]=="list":
        m=re.search(r"\b("+ "|".join(NUMWORDS[1:]) +r"|\d+)\b",q,re.I)
        n=(NUMWORDS.index(m[1].lower()) if m[1].lower() in NUMWORDS else int(m[1])) if m else 4
        # Years are qualifiers, not requested item counts.
        s["list_size"]=n if 1<=n<=10 else 4
        s["terms"]=sorted(meaningful(s["subject"])-set(NUMWORDS))
    return s
def semantic_query(q,attempt=0):
    raw=public_query(q);s=semantic_spec(raw)
    if s.get("role"):
        return (s["subject"]+" "+s.get("qualifier","")+" "+s["entity_type"]+" "+s["role"]).strip()[:240]
    if s["kind"]=="explanation" and s["terms"]:
        return (" ".join(s["terms"])+" "+("cause explanation" if raw.lower().startswith("why") else "process explanation"))[:240]
    if s["kind"]=="list" and attempt:
        return (raw.rstrip("?.!")+" examples list")[:240]
    return (raw if not attempt else raw.rstrip("?.!")+" reference facts")[:240]
def semantic_search(q,allowed,limit,trace):
    docs=search_sources(q,allowed,limit,trace)
    return [d for d in docs if not (len(d.get("text",""))<1000 and re.search(BAD,d.get("text",""),re.I))]
def relation_values(s,text):
    if not s.get("role"):return []
    subject=re.escape(s["subject"]);verb=s["verb"];role=s["role"]
    # Preserve name case while matching work titles and relation verbs case-insensitively.
    title=r"(?i:"+subject+r")"
    if not re.search(title,text):return []
    if role=="author" and s["entity_type"]!="screenplay" and re.search(r"\b(?:screenplays?|screenwriters?|parody|adaptation by)\b",text,re.I):return []
    active={"written":"wrote|authored","composed":"composed","directed":"directed","painted":"painted","founded":"founded","discovered":"discovered","invented":"invented"}[verb]
    patterns=[title+r"[^.;!?]{0,100}?\b(?i:"+verb+r")\s+(?i:by)\s+("+PERSON+r")",
        r"("+PERSON+r")\s+(?i:"+active+r")\s+(?:the\s+)?[\"“]?"+title]
    if role=="author":
        patterns += [r"("+PERSON+r")[’']s\s+(?:\d{4}\s+)?(?i:novel|book|play|poem|story)\s+[\"“]?"+title,
        title+r"[^.;!?]{0,80}?\b(?i:novel|book|play|poem|story)\s+(?i:by)\s+("+PERSON+r")"]
        # Traditional attribution is still attribution, not certainty.
        patterns += [title+r"[^.;!?]{0,100}?\b(?i:attributed to)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,3})"]
    return list(dict.fromkeys(m[1].strip() for pat in patterns for m in re.finditer(pat,text)))
def semantic_rank(s,docs,trace):
    ranked=structured_rank(s,docs,lambda *a:None)
    wanted=set(s["terms"])
    if s.get("role"):
        # Recover relation-bearing sentences even if prior ranking discarded them.
        for i,d in enumerate(docs):
            for j,line in enumerate(sentences(d.get("body") or d.get("text") or "")):
                if relation_values(s,line):ranked.append({"doc":i,"text":line,"context":line,"score":30,"id":f"R{i}_{j}"})
    out=[];seen=set()
    for c in ranked:
        t=c["text"];d=docs[c["doc"]]
        if re.search(BAD,t,re.I):continue
        if t.endswith("?"):continue
        if s.get("role"):
            if relation_values(s,t):c["score"]+=15
            elif not wanted<=meaningful(t):c["score"]-=12
        elif s["kind"]=="explanation":
            if not wanted&meaningful(t):c["score"]-=15
            if re.search(r"\b(?:television series|episode|season finale)\b",t,re.I) and not re.search(r"\b(?:television|show|series|episode)\b",s["question"],re.I):c["score"]-=25
        key=(c["doc"],t)
        if c["score"]>0 and key not in seen:out.append(c);seen.add(key)
    out.sort(key=lambda c:c["score"],reverse=True)
    for c in out[:16]:trace("semantic_rank",docs[c["doc"]]["title"],f"{c['id']} {c['score']:.2f} | {c['text']}")
    return out[:32]
def norm(s):
    return re.sub(r"[\W_]+","",s.casefold())
def list_candidates(s,ranked,docs):
    """Only explicit enumerations in relevant passages. No arbitrary title extraction."""
    found={};wanted=set(s["terms"])
    for c in ranked:
        t=c["text"];d=docs[c["doc"]]
        if not wanted<=meaningful(t+" "+d["title"]):continue
        if re.search(r"\b(?:not included|excluding|except|unlike|not examples)\b",t,re.I):continue
        matches=[]
        m=re.search(r"\b(?:examples include|such as|including|consist of|are as follows|ranging from)\s+([^.!?]{3,250})",t,re.I)
        if m:matches.append(m[1])
        # Explicit membership statement, e.g. 'The noble gases are helium, neon, ...'.
        m=re.search(r"^(.{2,100}?)\s+(?:are|include|comprise)\s+([^.!?]{3,250})",t,re.I)
        if m and wanted<=meaningful(m[1]):matches.append(m[2])
        for group in matches:
            parts=re.split(r"\s*(?:,|;|\band\b|\bto\b)\s*",group,flags=re.I)
            if len(parts)<3:continue
            for item in parts:
                item=item.strip(" .:;\"“”")
                if not item or len(item.split())>7 or len(item)>65 or re.search(r"\b(?:which|because|that|were|was|is|are|with|other|etc)\b",item,re.I):continue
                if not re.search(r"[A-Za-z]",item):continue
                found.setdefault(norm(item),(item,c["doc"]))
    return list(found.values())
def semantic_direct(s,ranked,docs):
    if s.get("role"):
        groups=defaultdict(dict)
        for c in ranked:
            for v in relation_values(s,c["text"]):
                d=docs[c["doc"]];host=publisher(d) if d.get("url") else str(c["doc"])
                groups[norm(v)].setdefault(host,(v,c["doc"]))
        if len(groups)==1:
            best=next(iter(groups.values()))
            if len(best)>=2:
                v=next(iter(best.values()))[0]
                return f"{s['subject']} was {s['verb']} by {v}.",[x[1] for x in best.values()],{"value":v,"publishers":list(best)}
        return None
    if s["kind"]=="list":
        items=list_candidates(s,ranked,docs);n=s["list_size"]
        if len(items)>=n:
            return "; ".join(v for v,_ in items[:n]),[i for _,i in items[:n]],{"items":[v for v,_ in items[:n]],"method":"explicit enumeration"}
        return None
    return structured_direct(s,ranked,docs)
def semantic_check(answer,chosen,s):
    if not check(answer,chosen,s):return False
    if s.get("role"):
        vals={norm(v) for c,_ in chosen for v in relation_values(s,c["text"])}
        return len(vals)==1 and any(v in norm(answer) for v in vals)
    if s["kind"]=="list":
        items=[x.strip(" .\n") for x in answer.split(";") if x.strip()]
        if len({norm(x) for x in items})<s["list_size"]:return False
        return all(not re.fullmatch(r"[PLR]\d+(?:_\d+)?",x,re.I) and len(x)<=65 and ":" not in x and any(re.search(r"(?<!\w)"+re.escape(x)+r"(?!\w)",c["text"],re.I) for c,_ in chosen) for x in items)
    if s["kind"]=="explanation":
        wanted=set(s["terms"])
        if wanted and not wanted&meaningful(answer):return False
    return True

def research_semantic(question,public_question,local_docs,generate,allowed,mode="adaptive",trace=lambda *a:None,limit=5,rounds=2,search=semantic_search,snapshot=lambda data:None):
    spec=semantic_spec(question);trace("semantic_plan","question",json.dumps(spec))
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
            q=semantic_query(public_question,attempt)
            trace("consensus_search","public",q)
            try:
                hits=search(q,allowed,limit,trace);collected.extend(hits);add(hits)
            except Exception as exc:trace("consensus_search_failed","provider",error_detail(exc))
        if not docs:add([d for d in local_docs if d.get("provider")!="manual" and len(wanted&tokens(d["title"]))>=min(2,len(wanted))][:3])
        ranked=semantic_rank(spec,docs,trace)
        snapshot({"question":question,"spec":spec,"ranked":ranked[:32],"docs":[{k:d.get(k,"") for k in ("title","url","provider")} for d in docs]})
        direct=semantic_direct(spec,ranked,docs)
        if direct is None and spec["kind"]=="measurement":direct=consensus(spec,ranked,docs)
        if direct:
            answer,ids,detail=direct;trace("consensus_agreement","python",json.dumps(detail))
            return answer,"source_extracted",source_info([docs[i] for i in dict.fromkeys(ids)]),collected
        chosen=context_for(ranked,docs)
        if not chosen:continue
        context="\n".join(c["text"] for c,_ in chosen);trace("consensus_context","agent",context)
        instruction="Answer only the exact question in one short sentence, using the evidence. Do not add background, other numbers, or related facts. If unsupported, say cannot determine."
        if spec["kind"]=="list":instruction=f"Copy {spec['list_size']} actual item names from the evidence that belong to the requested category. Separate names with semicolons. Never output passage IDs or source names. If not enough supported items, say cannot determine."
        try:
            answer=generate(instruction+"\nQuestion: "+question,[],context).strip()
            trace("semantic_draft","agent",answer)
            if semantic_check(answer,chosen,spec):
                # Numeric presence is not semantic proof; label honestly.
                # Deep mode asks for review, but a rejection triggers a focused rewrite.
                if mode=="deep":
                    review=generate("Identify a specific unsupported claim or wrong relationship in this answer. If none, reply OK. Question: "+question+"\nAnswer: "+answer,[],context).strip()
                    trace("consensus_review","agent",review)
                    if review.upper().rstrip(".!")!="OK":
                        answer=generate(instruction+"\nCorrect any unsupported details in this draft: "+answer+"\nQuestion: "+question,[],context).strip()
                        if not semantic_check(answer,chosen,spec):continue
                ids=list(dict.fromkeys(c["doc"] for c,_ in chosen))
                return answer,"source_based",source_info([docs[i] for i in ids]),collected
            trace("consensus_retry","validation","Unsupported numerical claim or missing answer")
        except Exception as exc:trace("consensus_model_failed","agent",error_detail(exc))
    if chosen:
        ids=list(dict.fromkeys(c["doc"] for c,_ in chosen))
        return "I found some information, but couldn't confirm a reliable answer to that question.","evidence_only",source_info([docs[i] for i in ids]),collected
    return "I couldn't find enough relevant evidence to answer that question.","no_evidence",[],collected
