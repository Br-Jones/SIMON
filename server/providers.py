"""Explicit, allowlisted public search adapters. No arbitrary URL fetching."""
import os,re,html
import httpx
from .http_config import PUBLIC_HEADERS
from .knowledge import wikipedia,openalex
from .films import film_year,film_examples
from urllib.parse import urlsplit
def request(url,params):
    with httpx.Client(timeout=8,trust_env=False,follow_redirects=False,headers=PUBLIC_HEADERS) as client:
        r=client.get(url,params=params);r.raise_for_status();return r.json()
def clean(s):
    return html.unescape(re.sub(r"<[^>]*>","",str(s or ""))).strip()
def crossref(q):
    data=request("https://api.crossref.org/works",{"query.bibliographic":q,"rows":4})
    out=[]
    for item in data.get("message",{}).get("items",[]):
        abstract=clean(item.get("abstract"))
        if not abstract:continue
        title=clean((item.get("title") or [""])[0])
        out.append(dict(title=title,text=abstract,url=item.get("URL",""),provider="Crossref"))
    return out
def wikidata(q):
    # Entity descriptions are evidence only for the description itself.
    data=request("https://www.wikidata.org/w/api.php",{"action":"wbsearchentities","search":q,"language":"en","format":"json","limit":4})
    return [dict(title=x["label"],text=x["label"]+": "+x["description"],url="https://www.wikidata.org/wiki/"+x["id"],provider="Wikidata") for x in data.get("search",[]) if x.get("description") and re.fullmatch(r"Q\d+",x.get("id",""))]
def websearch(q):
    # User-operated SearXNG instance, configured explicitly at startup.
    base=os.getenv("SIMON_SEARXNG_URL","").rstrip("/")
    if not base:return []
    u=urlsplit(base)
    if u.scheme not in ("http","https") or not u.hostname or u.username or u.password or u.query or u.fragment:raise ValueError("Invalid SearXNG URL")
    data=request(base+"/search",{"q":q,"format":"json"})
    return [dict(title=clean(x.get("title")),text=clean(x.get("content")),url=x.get("url",""),provider="SearXNG snippet") for x in data.get("results",[])[:12] if x.get("content")]
def registry():
    return {"Wikipedia":lambda q:wikipedia(q,3),"Wikidata":wikidata,"OpenAlex":lambda q:openalex(q,3),"Crossref":crossref,**({"Web search":websearch} if os.getenv("SIMON_SEARXNG_URL") else {})}
def public_queries(question):
    text=re.sub(r"^\s*(?:look up|search wikipedia for)\s+","",question,flags=re.I).strip(" ?.!")[:240]
    # Entity-first searches work much better on encyclopedia/entity APIs.
    subject=re.sub(r"^(?:how (?:tall|high|old|long|wide|heavy|far) (?:is|was|are|were)|(?:who|what|where|when) (?:is|was|are|were))\s+","",text,flags=re.I).strip()
    subject=re.sub(r"^(?:what is the (?:height|elevation|population|age) of)\s+","",subject,flags=re.I)
    subject=re.sub(r"^(?:the )?first moon landing$","Apollo 11",subject,flags=re.I)
    subject=re.sub(r"^(?:the )?moon from (?:the )?earth$","Moon",subject,flags=re.I)
    return list(dict.fromkeys(x for x in (subject,text) if x))

def academic_question(question):
    return bool(re.search(r"\b(?:study|studies|research|paper|scientific|clinical|experiment|journal|evidence|mechanism|miocene|prehistoric|geological)\b",question,re.I) or re.match(r"how does\b",question,re.I))
