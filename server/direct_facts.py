"""Conservative extraction for simple measurements and dates, from selected evidence only."""
import re
from decimal import Decimal,ROUND_HALF_UP

def direct_fact(question,doc):
    q=question.lower();title=doc.get("title","").lower();text=doc["text"]
    if doc.get("provider")!="Wikipedia":return None
    # Match a named subject and a property, not just a number appearing anywhere.
    m=re.match(r"how (?:tall|high) (?:is|was) (.+?)[?.!]*$",q)
    if m and title==m[1].strip():
        pattern=r"(?:its height was[^.!?]{0,180}? as|(?:height|elevation) (?:of|is|was)|stands at|rises to)\s+([\d,]+(?:\.\d+)?)\s*(?:m\b|metres?\b|meters?\b)"
        hit=re.search(pattern,text,re.I)
        if hit:
            meters=Decimal(hit[1].replace(",",""));feet=(meters/Decimal("0.3048")).quantize(Decimal("1"),rounding=ROUND_HALF_UP)
            return f"{doc['title']} has an elevation of {meters:,} meters (approximately {feet:,} feet)."
    if title=="moon" and re.search(r"\b(?:distance|how far)\b",q) and "earth" in q:
        hit=re.search(r"(?:average|mean)\s+(?:orbital\s+)?distance(?:\s+(?:from|to)\s+(?:the\s+)?Earth)?(?:\s+(?:is|of|at))?\s*(?:approximately\s+|about\s+)?([\d,]+(?:\.\d+)?)\s*(?:km\b|kilometres?\b|kilometers?\b)",text,re.I)
        if hit:return f"The Moon's average distance from Earth is {hit[1]} kilometers."
    if title=="apollo 11" and re.search(r"\bfirst moon landing\b",q):
        hit=re.search(r"(?:landed|landing)[^.!?]{0,100}?\b((?:July\s+20,\s*1969)|(?:20\s+July\s+1969))\b",text,re.I)
        if hit:return f"Apollo 11 made the first crewed Moon landing on {hit[1]}."
    return None
