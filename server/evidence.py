"""Bounded, conservative factual routing and source checking."""
import re,json
def factual(text):
    return bool(re.match(r"^\s*(?:who|what|when|where|why|how|which|is|are|was|were|did|does|do|tell me about|list|name|give me|explain|look up|search wikipedia for)\b",text,re.I))
def query_for(text,history):
    query=re.sub(r"^\s*(?:look up|search wikipedia for)\s+","",text,flags=re.I).strip()
    # Only use the current request. Never send prior conversation to external providers.
    return query[:240]
def numeric_claims(answer,evidence):
    def norm(s):
        s=re.sub(r"(?<=\d),(?=\d)","",s)
        words="zero one two three four five six seven eight nine ten eleven twelve".split()
        return re.sub(r"\b(?:"+"|".join(words)+r")\b",lambda m:str(words.index(m.group().lower())),s,flags=re.I)
    pattern=r"(?<!\w)\d+(?:\.\d+)?"
    return set(re.findall(pattern,norm(answer))) <= set(re.findall(pattern,norm(evidence)))
def grounded_answer(question,source,generate,verify=True):
    evidence=source["text"][:3000]
    candidate=generate("Answer this question in one or two sentences: "+question,[],evidence)
    if not numeric_claims(candidate,evidence):
        return "I found a source, but couldn't confirm the numerical details of an answer.","unconfirmed"
    if verify:
        verdict=generate("Check whether the candidate directly answers the question and every factual claim is supported by the evidence. Reply only PASS or FAIL. Question: "+question+"\nCandidate: "+candidate,[],evidence)
        if verdict.strip().upper()!="PASS":
            return "I found a source, but couldn't verify a reliable answer from it.","unconfirmed"
    return candidate,"source_checked" if verify else "source_based"
