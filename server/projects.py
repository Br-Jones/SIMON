"""Persistent, bounded research projects; all external queries derive from public project topics."""
import json, time, re, sqlite3
from contextlib import closing

def plan_topics(topic, generate):
    try:
        raw=generate("Create four distinct search subtopics for this public research topic. Return only a JSON array of strings. Topic: "+topic,[])
        items=json.loads(raw)
        if not isinstance(items,list): raise ValueError()
        items=list(dict.fromkeys(x.strip()[:100] for x in items if isinstance(x,str) and x.strip()))
        if len(items)<2: raise ValueError()
        return [(topic+" "+x)[:240] for x in items[:4]]
    except Exception:
        return [(topic+" "+suffix)[:240] for suffix in ("overview","history and development","technical principles","applications and limitations")]

class Projects:
    def __init__(self,path):
        self.path=path
        with self.connect() as db:
            db.executescript("""CREATE TABLE IF NOT EXISTS projects(id INTEGER PRIMARY KEY AUTOINCREMENT,topic TEXT NOT NULL,status TEXT NOT NULL,created REAL NOT NULL,limit_docs INTEGER NOT NULL,count INTEGER DEFAULT 0,error TEXT DEFAULT '');
            CREATE TABLE IF NOT EXISTS project_steps(project INTEGER NOT NULL,position INTEGER NOT NULL,query TEXT NOT NULL,status TEXT NOT NULL,count INTEGER DEFAULT 0,PRIMARY KEY(project,position));
            CREATE TABLE IF NOT EXISTS project_documents(project INTEGER NOT NULL,document TEXT NOT NULL,PRIMARY KEY(project,document));
            UPDATE projects SET status='interrupted' WHERE status IN ('queued','running');
            UPDATE project_steps SET status='interrupted' WHERE status='running';""")
            db.commit()
    def connect(self):
        db=sqlite3.connect(self.path,timeout=10);db.row_factory=sqlite3.Row
        return closing(db)
    def create(self,topic,limit_docs):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT count(*) FROM projects WHERE status IN ('queued','running')").fetchone()[0]>=3:raise ValueError("Project queue full")
            id=db.execute("INSERT INTO projects(topic,status,created,limit_docs) VALUES (?,'queued',?,?)",(topic,time.time(),limit_docs)).lastrowid
            db.commit();return id
    def list(self):
        with self.connect() as db:
            rows=[dict(r) for r in db.execute("SELECT * FROM projects ORDER BY id DESC LIMIT 50")]
            for r in rows:
                r["steps"]=[dict(s) for s in db.execute("SELECT position,query,status,count FROM project_steps WHERE project=? ORDER BY position",(r["id"],))]
                r["documents"]=[dict(d) for d in db.execute("SELECT d.id,d.title,d.url,d.provider FROM project_documents p JOIN documents d ON p.document=d.id WHERE p.project=?",(r["id"],))]
            return rows
    def cancel(self,id):
        with self.connect() as db:
            db.execute("UPDATE projects SET status='cancelled' WHERE id=? AND status IN ('queued','running')",(id,))
            db.execute("UPDATE project_steps SET status='cancelled' WHERE project=? AND status IN ('queued','running')",(id,));db.commit()
    def active(self,id):
        with self.connect() as db:
            r=db.execute("SELECT status FROM projects WHERE id=?",(id,)).fetchone()
            return bool(r and r["status"]=="running")
    def run(self,id,topic,limit_docs,allowed,generate,collect,save):
        with self.connect() as db:
            r=db.execute("UPDATE projects SET status='running' WHERE id=? AND status='queued'",(id,));db.commit()
            if not r.rowcount:return
        count=0;error="";failures=0
        permitted=lambda: allowed() and self.active(id)
        try:
            if not permitted():raise RuntimeError("Internet permission disabled")
            queries=plan_topics(topic,generate)
            with self.connect() as db:
                if not permitted():raise RuntimeError("Project stopped")
                db.executemany("INSERT INTO project_steps(project,position,query,status) VALUES (?,?,?,'queued')",[(id,i,q) for i,q in enumerate(queries)]);db.commit()
            for i,q in enumerate(queries):
                if not permitted():raise RuntimeError("Project stopped")
                if count>=limit_docs:break
                stepcount=0
                with self.connect() as db:
                    db.execute("UPDATE project_steps SET status='running' WHERE project=? AND position=? AND status='queued'",(id,i));db.commit()
                try:
                    for doc in collect(q,min(5,limit_docs-count),permitted):
                        if not permitted():break
                        key=save(doc["title"],doc["text"],doc["url"],doc["provider"],30*86400)
                        with self.connect() as db:
                            r=db.execute("INSERT OR IGNORE INTO project_documents VALUES (?,?)",(id,key))
                            if r.rowcount:count+=1;stepcount+=1
                            db.execute("UPDATE projects SET count=? WHERE id=?",(count,id));db.commit()
                        if count>=limit_docs:break
                    status="completed" if stepcount else "no_new_sources"
                except Exception:
                    failures+=1;status="failed"
                with self.connect() as db:
                    db.execute("UPDATE project_steps SET status=?,count=? WHERE project=? AND position=? AND status='running'",(status,stepcount,id,i));db.commit()
            if not permitted():raise RuntimeError("Project stopped")
            if not count:raise RuntimeError("No sources collected")
        except Exception as exc:error=str(exc)[:200]
        with self.connect() as db:
            db.execute("UPDATE project_steps SET status='skipped' WHERE project=? AND status IN ('queued','running')",(id,))
            db.execute("UPDATE projects SET status=?,error=? WHERE id=? AND status='running'",("failed" if error else "partial" if failures else "completed",error,id));db.commit()
