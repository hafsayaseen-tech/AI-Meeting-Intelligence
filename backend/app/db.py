import os, sqlite3
from contextlib import contextmanager
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()
URL=os.getenv("DATABASE_URL","sqlite:///./data/meeting.db")
PG=URL.startswith(("postgresql://","postgres://"))
SCHEMA=[
"""CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, created_at TEXT NOT NULL)""",
"""CREATE TABLE IF NOT EXISTS meetings (id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE, title TEXT NOT NULL, created_at TEXT NOT NULL, status TEXT NOT NULL, error TEXT, duration REAL, source TEXT NOT NULL)""",
"""CREATE TABLE IF NOT EXISTS recordings (meeting_id TEXT PRIMARY KEY REFERENCES meetings(id) ON DELETE CASCADE, path TEXT NOT NULL, filename TEXT NOT NULL)""",
"""CREATE TABLE IF NOT EXISTS transcripts (meeting_id TEXT PRIMARY KEY REFERENCES meetings(id) ON DELETE CASCADE, language TEXT, full_text TEXT NOT NULL)""",
"""CREATE TABLE IF NOT EXISTS speakers (id TEXT PRIMARY KEY, meeting_id TEXT NOT NULL REFERENCES meetings(id) ON DELETE CASCADE, label TEXT NOT NULL)""",
"""CREATE TABLE IF NOT EXISTS transcript_segments (id TEXT PRIMARY KEY, meeting_id TEXT NOT NULL REFERENCES transcripts(meeting_id) ON DELETE CASCADE, speaker_id TEXT NOT NULL REFERENCES speakers(id) ON DELETE CASCADE, start_time REAL NOT NULL, end_time REAL NOT NULL, text TEXT NOT NULL, ordinal INTEGER NOT NULL)""",
"""CREATE TABLE IF NOT EXISTS summaries (meeting_id TEXT PRIMARY KEY REFERENCES meetings(id) ON DELETE CASCADE, output TEXT NOT NULL)""",
"""CREATE INDEX IF NOT EXISTS idx_meetings_user ON meetings(user_id,created_at)""",
"""CREATE INDEX IF NOT EXISTS idx_segments_meeting ON transcript_segments(meeting_id,ordinal)"""
]
class Session:
    def __init__(self,conn): self.conn=conn
    def run(self,sql,args=()):
        return self.conn.execute(sql.replace("?", "%s") if PG else sql,args)
    def one(self,sql,args=()):
        row=self.run(sql,args).fetchone()
        return dict(row) if row else None
    def all(self,sql,args=()):
        return [dict(row) for row in self.run(sql,args).fetchall()]
@contextmanager
def db():
    if PG:
        import psycopg
        from psycopg.rows import dict_row
        conn=psycopg.connect(URL,row_factory=dict_row)
    else:
        path=URL.removeprefix("sqlite:///")
        Path(path).parent.mkdir(parents=True,exist_ok=True)
        conn=sqlite3.connect(path,timeout=30)
        conn.row_factory=sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield Session(conn)
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()
def init():
    with db() as s:
        for sql in SCHEMA:s.run(sql)
        s.run("UPDATE meetings SET status='failed',error='Processing interrupted. Retry to resume.' WHERE status IN ('queued','processing')")
