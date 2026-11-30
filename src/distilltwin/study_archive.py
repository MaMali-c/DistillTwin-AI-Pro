"""Local single-user study archive, bounded to 50 reports; no supplied paths."""
import json, os, sqlite3, time
from pathlib import Path
from contextlib import contextmanager

@contextmanager
def connection():
    path=Path(os.environ.get('DISTILLTWIN_STUDY_DB',str(Path.cwd()/'var'/'validation.sqlite3')))
    path.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(path,timeout=15)
    db.execute('CREATE TABLE IF NOT EXISTS studies (id TEXT PRIMARY KEY, created REAL, payload TEXT)')
    try:
        with db:
            yield db
    finally:
        db.close()

def save(study):
    raw=json.dumps(study,allow_nan=False)
    if len(raw.encode())>20_000_000:raise ValueError('Study exceeds 20 MB archive limit; export JSON directly')
    with connection() as db:
        db.execute('INSERT OR REPLACE INTO studies VALUES (?,?,?)',(study['id'],time.time(),raw))
        db.execute('DELETE FROM studies WHERE id NOT IN (SELECT id FROM studies ORDER BY created DESC LIMIT 50)')

def get(key):
    with connection() as db: row=db.execute('SELECT payload FROM studies WHERE id=?',(key,)).fetchone()
    if row is None:raise KeyError(key)
    return json.loads(row[0])

def listing():
    with connection() as db: rows=db.execute('SELECT payload FROM studies ORDER BY created DESC').fetchall()
    return [dict(id=s['id'],status=s['status'],kind=s.get('kind','verification'),created=s['created']) for (raw,) in rows for s in [json.loads(raw)]]

def delete(key):
    with connection() as db:db.execute('DELETE FROM studies WHERE id=?',(key,))
