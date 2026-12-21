"""Durable, allowlisted background tasks; no model-generated code or shell access."""
import sqlite3
import time
from contextlib import closing

class Tasks:
    def __init__(self, path, clock=time.time):
        self.path, self.clock = path, clock
        with self.connect() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS agent_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, topic TEXT NOT NULL,
                status TEXT NOT NULL, created REAL NOT NULL, next_run REAL NOT NULL,
                interval INTEGER NOT NULL, ends REAL, runs INTEGER DEFAULT 0,
                failures INTEGER DEFAULT 0, result TEXT DEFAULT '', error TEXT DEFAULT '');
            CREATE TABLE IF NOT EXISTS agent_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT, task INTEGER NOT NULL, at REAL NOT NULL,
                ok INTEGER NOT NULL, result TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS agent_runs_task ON agent_runs(task,id);
            CREATE TABLE IF NOT EXISTS agent_notices (
                id INTEGER PRIMARY KEY AUTOINCREMENT, task INTEGER NOT NULL, at REAL NOT NULL,
                message TEXT NOT NULL, dismissed INTEGER DEFAULT 0);
            UPDATE agent_tasks SET status='queued' WHERE status='running';
            """)
            db.commit()

    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        return closing(db)

    def create(self, kind, topic, interval=0, duration=None):
        if kind not in {'minecraft', 'research'} or not isinstance(topic,str) or not 1<=len(topic)<=240:
            raise ValueError('Invalid task')
        if interval and not 60<=interval<=604800:
            raise ValueError('Interval must be between one minute and one week')
        if kind=='minecraft' and not interval:
            raise ValueError('Minecraft monitoring requires an interval')
        if duration is not None and (not interval or not 1<=duration<=365*86400):
            raise ValueError('Invalid duration')
        now=self.clock()
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute("SELECT count(*) FROM agent_tasks WHERE status IN ('queued','running','paused')").fetchone()[0]>=20:
                raise ValueError('Task queue full')
            if kind=='minecraft' and db.execute("SELECT 1 FROM agent_tasks WHERE kind='minecraft' AND status IN ('queued','running','paused')").fetchone():
                raise ValueError('Minecraft monitoring is already active')
            id=db.execute("INSERT INTO agent_tasks(kind,topic,status,created,next_run,interval,ends) VALUES (?,?,'queued',?,?,?,?)",
                          (kind,topic,now,now,interval,now+duration if duration else None)).lastrowid
            db.commit()
            return id

    def list(self):
        with self.connect() as db:
            return [dict(r) for r in db.execute('SELECT * FROM agent_tasks ORDER BY id DESC LIMIT 100')]

    def active(self,id):
        with self.connect() as db:
            row=db.execute('SELECT status FROM agent_tasks WHERE id=?',(id,)).fetchone()
            return bool(row and row[0]=='running')

    def cancel(self,id):
        with self.connect() as db:
            changed=db.execute("UPDATE agent_tasks SET status='cancelled' WHERE id=? AND status IN ('queued','running','paused')",(id,)).rowcount
            db.commit()
            return bool(changed)

    def notices(self):
        with self.connect() as db:
            return [dict(r) for r in db.execute('SELECT * FROM agent_notices WHERE dismissed=0 ORDER BY id DESC LIMIT 50')]

    def dismiss(self,id):
        with self.connect() as db:
            db.execute('UPDATE agent_notices SET dismissed=1 WHERE id=?',(id,));db.commit()

    def report(self,id):
        with self.connect() as db:
            row=db.execute('SELECT * FROM agent_tasks WHERE id=?',(id,)).fetchone()
            if not row: return None
            samples=[dict(r) for r in db.execute('SELECT at,ok,result FROM agent_runs WHERE task=? ORDER BY id DESC LIMIT 100',(id,))]
            return {**dict(row),'samples':samples}

    def _notice(self,db,id,message):
        db.execute('INSERT INTO agent_notices(task,at,message) VALUES (?,?,?)',(id,self.clock(),message[:500]))

    def step(self, kind, execute, allowed=lambda:True):
        """Claim at most one due task atomically, then record its actual outcome."""
        now=self.clock()
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            expired=db.execute("SELECT * FROM agent_tasks WHERE kind=? AND status IN ('queued','paused') AND ends<=?",(kind,now)).fetchall()
            for t in expired:
                db.execute("UPDATE agent_tasks SET status='completed' WHERE id=?",(t['id'],))
                self._notice(db,t['id'],f"Task {t['id']} finished: {t['topic']}. {t['runs']} checks, {t['failures']} failures. Last result: {t['result'] or 'No result'}")
            if not allowed():
                db.execute("UPDATE agent_tasks SET status='paused' WHERE kind=? AND status='queued' AND next_run<=?",(kind,now))
                db.commit();return False
            db.execute("UPDATE agent_tasks SET status='queued' WHERE kind=? AND status='paused'",(kind,))
            row=db.execute("SELECT * FROM agent_tasks WHERE kind=? AND status='queued' AND next_run<=? ORDER BY next_run,id LIMIT 1",(kind,now)).fetchone()
            if not row: db.commit();return False
            t=dict(row);id=t['id']
            db.execute("UPDATE agent_tasks SET status='running' WHERE id=?",(id,));db.commit()
        result='';error=''
        try:
            result=str(execute(t,lambda:self.active(id) and allowed()))[:1000]
        except Exception as exc:
            error=str(exc)[:300] or type(exc).__name__
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if not db.execute("SELECT 1 FROM agent_tasks WHERE id=? AND status='running'",(id,)).fetchone():
                db.commit();return True
            if not allowed():
                db.execute("UPDATE agent_tasks SET status='paused' WHERE id=?",(id,));db.commit();return True
            done=self.clock()
            next_run=done+t['interval']
            state='queued' if t['interval'] else ('failed' if error else 'completed')
            if t['ends'] is not None: next_run=min(next_run,t['ends'])
            db.execute('INSERT INTO agent_runs(task,at,ok,result) VALUES (?,?,?,?)',(id,done,int(not error),error or result))
            db.execute('UPDATE agent_tasks SET status=?,next_run=?,runs=runs+1,failures=failures+?,result=?,error=? WHERE id=?',
                       (state,next_run,int(bool(error)),result or t['result'],error,id))
            if state in {'completed','failed'}:
                self._notice(db,id,f"Task {id} {state}: {t['topic']}. {error or result}")
            elif kind=='minecraft' and (bool(error)!=bool(t['error']) or not t['runs']):
                self._notice(db,id,f"Minecraft monitor: {error or result}")
            elif kind=='research':
                self._notice(db,id,f"Research task {id}: {error or result}")
            db.commit()
        return True

    def worker(self,kind,execute,allowed,stop):
        while not stop.is_set():
            try: self.step(kind,execute,allowed)
            except sqlite3.Error: pass
            stop.wait(2)
