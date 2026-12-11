"""Structured year-specific film retrieval from Wikipedia's category index."""
import re
import httpx
from .http_config import PUBLIC_HEADERS

def film_year(question):
    if not re.search(r"\b(?:films?|movies?)\b",question,re.I):return None
    if re.search(r"\b(?:best|top|highest|worst|horror|comedy|action|animated|disney|american|british|directed|starring|how many|count|first|last)\b",question,re.I):return None
    if not re.search(r"\b(?:released|came out|films? (?:of|in|from)|movies? (?:of|in|from))\b",question,re.I):return None
    years=re.findall(r"\b(?:18|19|20)\d{2}\b",question)
    return int(years[0]) if len(years)==1 else None

def film_examples(year,allowed,client_factory=httpx.Client):
    if not allowed():return None
    category=f"Category:{year} films"
    with client_factory(timeout=10,trust_env=False,headers=PUBLIC_HEADERS) as client:
        r=client.get("https://en.wikipedia.org/w/api.php",params={"action":"query","list":"categorymembers","cmtitle":category,"cmnamespace":0,"cmtype":"page","cmlimit":20,"format":"json"})
        r.raise_for_status()
        titles=[x["title"] for x in r.json().get("query",{}).get("categorymembers",[]) if x.get("title") and not x["title"].startswith(("List of ","Wikipedia:"))]
    if not titles:return None
    return {"title":category,"url":f"https://en.wikipedia.org/wiki/Category:{year}_films","provider":"Wikipedia category index","text":f"Examples listed in Wikipedia's {year} films category: "+"; ".join(titles[:10])+"."}
