"""Hybrid retrieval engine: original source chunks and one answer synthesis."""
import re
from .intelligence_simple import search_sources,public_query
from .intelligence_v3 import source_weight
from .knowledge import terms
from .retrieval import context_for
from .agent import source_info
from .evidence import numeric_claims

def research_hybrid(question,public_question,local_docs,generate,allowed,mode="adaptive",trace=lambda *a:None,limit=5,rounds=2,search=search_sources):
    limit=min(limit,3 if mode=="fast" else 10 if mode=="deep" else 5)
    query=set(terms(question));collected=[]
    # Manual notes are already ranked by FTS; allow matches in the body alone.
    docs=[d for d in local_docs if d.get("provider")=="manual" and query&set(terms(d["title"]+" "+(d.get("body") or d.get("text") or "")[:100000]))][:3]
    if not docs and allowed():
        for r in range(1 if mode=="fast" else min(rounds,3)):
            if not allowed():break
            q=public_query(public_question)
            if r:q=(q.rstrip("?")+" facts")[:240]
            hits=search(q,allowed,limit,trace)
            collected.extend(hits)
            seen={d.get("url") for d in docs}
            docs.extend(d for d in hits if d.get("url") not in seen and source_weight(d)>0)
            if len(docs)>=2:break
    if not docs:
        docs=[d for d in local_docs if d.get("provider")!="manual" and source_weight(d)>0 and len(query&set(terms(d["title"])))>=min(2,len(query))][:3]
    selected=context_for(question,docs,trace)
    if not selected:return "I couldn't find relevant information to answer that question.","no_evidence",[],collected
    context="\n\n".join(docs[c["doc"]]["title"][:80]+"\n"+c["text"] for c in selected)
    used=list(dict.fromkeys(c["doc"] for c in selected))
    sources=source_info([docs[i] for i in used])
    trace("hybrid_answer_context","agent",context)
    answer=generate("Answer the question in one or two natural sentences using the supplied evidence. Do not mention source numbers. Distinguish the requested event, entity and measurement from related facts. If the evidence disagrees or is insufficient, say so. Do not invent conversions or details.\nQuestion: "+question,[],context).strip()
    trace("hybrid_answer","agent",answer)
    if answer and not re.search(r"\b(?:cannot determine|can't determine|not enough information|insufficient information|no information)\b",answer,re.I) and numeric_claims(answer,context):
        return answer,"source_based",sources,collected
    return "I found these passages, but couldn't confirm a direct answer:\n\n"+context,"evidence_only",sources,collected
