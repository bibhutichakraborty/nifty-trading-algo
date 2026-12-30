import sqlite3, json
from pathlib import Path
class Storage:
    def __init__(self,path):
        Path(path).parent.mkdir(parents=True,exist_ok=True); self.db=sqlite3.connect(path,check_same_thread=False)
        self.db.execute('CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value TEXT NOT NULL)')
        self.db.execute('CREATE TABLE IF NOT EXISTS orders (internal_id TEXT PRIMARY KEY, payload TEXT NOT NULL)'); self.db.commit()
    def set(self,key,value): self.db.execute('INSERT OR REPLACE INTO kv VALUES (?,?)',(key,json.dumps(value))); self.db.commit()
    def get(self,key,default=None):
        row=self.db.execute('SELECT value FROM kv WHERE key=?',(key,)).fetchone(); return json.loads(row[0]) if row else default
    def save_order(self,oid,payload): self.db.execute('INSERT OR REPLACE INTO orders VALUES (?,?)',(oid,json.dumps(payload))); self.db.commit()
    def orders(self): return [(a,json.loads(b)) for a,b in self.db.execute('SELECT * FROM orders')]
