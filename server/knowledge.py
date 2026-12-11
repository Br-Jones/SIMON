"""Local document library and bounded public-topic research."""
import sqlite3, time, re, hashlib, threading
from contextlib import closing
from pathlib import Path
import httpx
from .http_config import PUBLIC_HEADERS

STOP=set("a an the is are was were of in on to for and or what who when where why how which tell me about please look up search wikipedia do does did it its".split())
def terms(q):
    return list(dict.fromkeys(w for w in re.findall(r"[a-z0-9]+",q.lower()) if w not in STOP and len(w)>1))[:20]

class Library:
    def __init__(self,path):
        self.path=path
        with self.connect() as db:
            db.executescript("""CREATE TABLE IF NOT EXISTS documents(id TEXT PRIMARY KEY,title TEXT NOT NULL,body TEXT NOT NULL,url TEXT NOT NULL,provider TEXT NOT NULL,created REAL NOT NULL,expires REAL);
            CREATE TABLE IF NOT EXISTS research(id INTEGER PRIMARY KEY AUTOINCREMENT,topic TEXT NOT NULL,status TEXT NOT NULL,count INTEGER DEFAULT 0,error TEXT DEFAULT '',created REAL NOT NULL);
            CREATE VIRTUAL TABLE IF NOT EXISTS document_search USING fts5(id UNINDEXED,title,body);
            UPDATE research SET status='interrupted' WHERE status IN ('queued','running');""")
            db.commit()
    def connect(self):
        db=sqlite3.connect(self.path,timeout=10)
        db.row_factory=sqlite3.Row
        return closing(db)
    def save(self,title,body,url="",provider="manual",ttl=None):
        title=title.strip()[:240];body=body.strip()[:100000]
        if not title or not body: raise ValueError("Title and content are required")
        id=hashlib.sha256((provider+"\n"+(url or title+"\n"+body)).encode()).hexdigest()[:32]
        now=time.time()
        with self.connect() as db:
            db.execute("INSERT OR REPLACE INTO documents VALUES (?,?,?,?,?,?,?)",(id,title,body,url,provider,now,now+ttl if ttl else None))
            db.execute("DELETE FROM document_search WHERE id=?",(id,))
            db.execute("INSERT INTO document_search VALUES (?,?,?)",(id,title,body))
            db.commit()
        return id
    def search(self,q,limit=5):
        words=terms(q)
        if not words: return []
        match=" OR ".join('"'+w+'"' for w in words)
        with self.connect() as db:
            rows=db.execute("""SELECT d.*,snippet(document_search,2,'','',' … ',55) AS excerpt FROM document_search JOIN documents d ON d.id=document_search.id WHERE document_search MATCH ? AND (d.expires IS NULL OR d.expires>?) ORDER BY bm25(document_search,0,5,1) LIMIT ?""",(match,time.time(),limit)).fetchall()
        return [dict(r) for r in rows]
    def list(self):
        with self.connect() as db:
            return [dict(r) for r in db.execute("SELECT id,title,url,provider,created,expires,length(body) AS size FROM documents ORDER BY created DESC LIMIT 200")]
    def get(self,id):
        with self.connect() as db:
            r=db.execute("SELECT * FROM documents WHERE id=?",(id,)).fetchone()
            return dict(r) if r else None
    def delete(self,id):
        with self.connect() as db:
            db.execute("DELETE FROM document_search WHERE id=?",(id,))
            db.execute("DELETE FROM documents WHERE id=?",(id,))
            db.commit()
    def jobs(self):
        with self.connect() as db: return [dict(r) for r in db.execute("SELECT * FROM research ORDER BY id DESC LIMIT 100")]
    def enqueue(self,topic):
        with self.connect() as db:
            n=db.execute("SELECT count(*) FROM research WHERE status IN ('queued','running')").fetchone()[0]
            if n>=5: raise ValueError("Research queue is full")
            r=db.execute("INSERT INTO research(topic,status,created) VALUES (?,'queued',?)",(topic,time.time()))
            id=r.lastrowid;db.commit();return id
    def cancel(self,id):
        with self.connect() as db:
            db.execute("UPDATE research SET status='cancelled' WHERE id=? AND status IN ('queued','running')",(id,));db.commit()
    def active(self,id):
        with self.connect() as db:
            r=db.execute("SELECT status FROM research WHERE id=?",(id,)).fetchone()
            return r and r["status"]=="running"
    def run(self,id,topic,allowed,collect):
        with self.connect() as db:
            r=db.execute("UPDATE research SET status='running' WHERE id=? AND status='queued'",(id,));db.commit()
            if not r.rowcount:return
        count=0; error=""
        try:
            if not allowed(): raise RuntimeError("Internet permission disabled")
            for source in collect(topic,5):
                if not allowed() or not self.active(id): raise RuntimeError("Research stopped")
                self.save(source["title"],source["text"],source["url"],source["provider"],30*86400)
                count+=1
                with self.connect() as db:
                    db.execute("UPDATE research SET count=? WHERE id=?",(count,id));db.commit()
            if not count: raise RuntimeError("No sources found")
        except Exception as exc: error=str(exc)[:200]
        with self.connect() as db:
            db.execute("UPDATE research SET status=?,error=? WHERE id=? AND status='running'",("failed" if error else "completed",error,id));db.commit()

def wikipedia(query,limit=3):
    with httpx.Client(timeout=10,trust_env=False,headers=PUBLIC_HEADERS) as client:
        r=client.get("https://en.wikipedia.org/w/api.php",params={"action":"query","generator":"search","gsrsearch":query,"gsrlimit":limit,"prop":"extracts|info","explaintext":1,"exintro":1,"exchars":10000,"inprop":"url","format":"json"})
        r.raise_for_status()
        pages=r.json().get("query",{}).get("pages",{})
        return [{"title":p["title"],"text":p["extract"][:12000],"url":p.get("fullurl",""),"provider":"Wikipedia"} for p in sorted(pages.values(),key=lambda p:p.get("index",999)) if p.get("extract")]

def openalex(query,limit=3):
    with httpx.Client(timeout=10,trust_env=False,headers=PUBLIC_HEADERS) as client:
        r=client.get("https://api.openalex.org/works",params={"search":query,"per-page":limit})
        r.raise_for_status()
        out=[]
        for p in r.json().get("results",[]):
            idx=p.get("abstract_inverted_index") or {}
            tokens=sorted((pos,word) for word,positions in idx.items() for pos in positions)
            abstract=" ".join(word for _,word in tokens)
            if not abstract: continue
            title=p.get("display_name") or "Untitled study"
            out.append({"title":title,"text":f"{title}\nPublication year: {p.get('publication_year')}\nAbstract: {abstract[:10000]}","url":p.get("id",""),"provider":"OpenAlex"})
        return out

def collect_public(query,limit=5,allowed=lambda:True):
    errors=[];count=0
    for provider in (wikipedia,openalex):
        if not allowed(): break
        try:
            for doc in provider(query,min(3,limit-count)):
                if not allowed(): return
                yield doc
                count+=1
                if count>=limit:return
        except Exception as e:errors.append(type(e).__name__)
    if not count and errors: raise RuntimeError("Public providers unavailable: "+", ".join(errors))
