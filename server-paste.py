"""
Notes App - FastAPI Server
Handles authentication, note storage, tags, and syncing.
"""

from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime, timedelta
from passlib.context import CryptContext
from jose import JWTError, jwt
import sqlite3
import uuid
import os

# ── Config ────────────────────────────────────────────────────────────────────
SECRET_KEY = os.getenv("SECRET_KEY", "change-me-in-production-please")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7  # 1 week
DB_PATH = os.getenv("DB_PATH", "notes.db")

app = FastAPI(title="Notes Sync API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])

pwd_ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

# ── Database ──────────────────────────────────────────────────────────────────
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS notes (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            title TEXT NOT NULL DEFAULT '',
            content TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            deleted INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS tags (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            name TEXT NOT NULL,
            color TEXT NOT NULL DEFAULT '#6366f1',
            UNIQUE(user_id, name),
            FOREIGN KEY(user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS note_tags (
            note_id TEXT NOT NULL,
            tag_id TEXT NOT NULL,
            PRIMARY KEY(note_id, tag_id),
            FOREIGN KEY(note_id) REFERENCES notes(id),
            FOREIGN KEY(tag_id) REFERENCES tags(id)
        );
    """)
    conn.commit()
    conn.close()

init_db()

# ── Schemas ───────────────────────────────────────────────────────────────────
class UserCreate(BaseModel):
    username: str
    email: str
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str

class NoteCreate(BaseModel):
    id: Optional[str] = None
    title: str = ""
    content: str = ""
    tags: List[str] = []
    updated_at: Optional[str] = None

class NoteOut(BaseModel):
    id: str
    title: str
    content: str
    tags: List[str]
    created_at: str
    updated_at: str

class TagCreate(BaseModel):
    name: str
    color: str = "#6366f1"

class TagOut(BaseModel):
    id: str
    name: str
    color: str

class SyncRequest(BaseModel):
    last_sync: Optional[str] = None  # ISO timestamp; None = full sync
    notes: List[NoteCreate] = []     # local changes to push

# ── Auth helpers ──────────────────────────────────────────────────────────────
def hash_password(pw: str) -> str:
    return pwd_ctx.hash(pw)

def verify_password(pw: str, hashed: str) -> bool:
    return pwd_ctx.verify(pw, hashed)

def create_token(data: dict) -> str:
    payload = data.copy()
    payload["exp"] = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

def get_current_user(token: str = Depends(oauth2_scheme)) -> str:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: str = payload.get("sub")
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token")
        return user_id
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

# ── Auth routes ───────────────────────────────────────────────────────────────
@app.post("/auth/register", status_code=201)
def register(body: UserCreate):
    conn = get_db()
    try:
        user_id = str(uuid.uuid4())
        conn.execute(
            "INSERT INTO users (id, username, email, password_hash, created_at) VALUES (?,?,?,?,?)",
            (user_id, body.username, body.email, hash_password(body.password),
             datetime.utcnow().isoformat())
        )
        conn.commit()
        return {"id": user_id, "username": body.username}
    except sqlite3.IntegrityError:
        raise HTTPException(400, "Username or email already exists")
    finally:
        conn.close()

@app.post("/auth/login", response_model=Token)
def login(form: OAuth2PasswordRequestForm = Depends()):
    conn = get_db()
    row = conn.execute(
        "SELECT id, password_hash FROM users WHERE username=?", (form.username,)
    ).fetchone()
    conn.close()
    if not row or not verify_password(form.password, row["password_hash"]):
        raise HTTPException(401, "Invalid credentials")
    token = create_token({"sub": row["id"]})
    return {"access_token": token, "token_type": "bearer"}

@app.get("/auth/me")
def me(user_id: str = Depends(get_current_user)):
    conn = get_db()
    row = conn.execute("SELECT id, username, email FROM users WHERE id=?", (user_id,)).fetchone()
    conn.close()
    if not row:
        raise HTTPException(404, "User not found")
    return dict(row)

# ── Tag routes ────────────────────────────────────────────────────────────────
@app.get("/tags", response_model=List[TagOut])
def list_tags(user_id: str = Depends(get_current_user)):
    conn = get_db()
    rows = conn.execute("SELECT id, name, color FROM tags WHERE user_id=?", (user_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]

@app.post("/tags", response_model=TagOut, status_code=201)
def create_tag(body: TagCreate, user_id: str = Depends(get_current_user)):
    conn = get_db()
    tag_id = str(uuid.uuid4())
    try:
        conn.execute("INSERT INTO tags (id, user_id, name, color) VALUES (?,?,?,?)",
                     (tag_id, user_id, body.name, body.color))
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        row = conn.execute("SELECT id, name, color FROM tags WHERE user_id=? AND name=?",
                           (user_id, body.name)).fetchone()
        return dict(row)
    conn.close()
    return {"id": tag_id, "name": body.name, "color": body.color}

@app.delete("/tags/{tag_id}", status_code=204)
def delete_tag(tag_id: str, user_id: str = Depends(get_current_user)):
    conn = get_db()
    conn.execute("DELETE FROM note_tags WHERE tag_id=?", (tag_id,))
    conn.execute("DELETE FROM tags WHERE id=? AND user_id=?", (tag_id, user_id))
    conn.commit()
    conn.close()

# ── Note helpers ──────────────────────────────────────────────────────────────
def _fetch_note_tags(conn, note_id: str) -> List[str]:
    rows = conn.execute(
        "SELECT t.name FROM tags t JOIN note_tags nt ON t.id=nt.tag_id WHERE nt.note_id=?",
        (note_id,)
    ).fetchall()
    return [r["name"] for r in rows]

def _set_note_tags(conn, note_id: str, user_id: str, tag_names: List[str]):
    conn.execute("DELETE FROM note_tags WHERE note_id=?", (note_id,))
    for name in tag_names:
        row = conn.execute("SELECT id FROM tags WHERE user_id=? AND name=?",
                           (user_id, name)).fetchone()
        if row:
            tag_id = row["id"]
        else:
            tag_id = str(uuid.uuid4())
            conn.execute("INSERT INTO tags (id, user_id, name, color) VALUES (?,?,?,?)",
                         (tag_id, user_id, name, "#6366f1"))
        conn.execute("INSERT OR IGNORE INTO note_tags (note_id, tag_id) VALUES (?,?)",
                     (note_id, tag_id))

# ── Note routes ───────────────────────────────────────────────────────────────
@app.get("/notes", response_model=List[NoteOut])
def list_notes(search: Optional[str] = None, tag: Optional[str] = None,
               user_id: str = Depends(get_current_user)):
    conn = get_db()
    query = "SELECT DISTINCT n.id, n.title, n.content, n.created_at, n.updated_at FROM notes n"
    params = []
    joins, wheres = [], ["n.user_id=?", "n.deleted=0"]
    params.append(user_id)

    if tag:
        joins.append("JOIN note_tags nt ON n.id=nt.note_id JOIN tags t ON nt.tag_id=t.id")
        wheres.append("t.name=?")
        params.append(tag)
    if search:
        wheres.append("(n.title LIKE ? OR n.content LIKE ?)")
        params += [f"%{search}%", f"%{search}%"]

    if joins:
        query += " " + " ".join(joins)
    query += " WHERE " + " AND ".join(wheres) + " ORDER BY n.updated_at DESC"

    rows = conn.execute(query, params).fetchall()
    result = []
    for r in rows:
        note = dict(r)
        note["tags"] = _fetch_note_tags(conn, r["id"])
        result.append(note)
    conn.close()
    return result

@app.post("/notes", response_model=NoteOut, status_code=201)
def create_note(body: NoteCreate, user_id: str = Depends(get_current_user)):
    conn = get_db()
    note_id = body.id or str(uuid.uuid4())
    now = datetime.utcnow().isoformat()
    conn.execute(
        "INSERT INTO notes (id, user_id, title, content, created_at, updated_at) VALUES (?,?,?,?,?,?)",
        (note_id, user_id, body.title, body.content, now, body.updated_at or now)
    )
    _set_note_tags(conn, note_id, user_id, body.tags)
    conn.commit()
    tags = _fetch_note_tags(conn, note_id)
    row = conn.execute("SELECT * FROM notes WHERE id=?", (note_id,)).fetchone()
    conn.close()
    return {**dict(row), "tags": tags}

@app.put("/notes/{note_id}", response_model=NoteOut)
def update_note(note_id: str, body: NoteCreate, user_id: str = Depends(get_current_user)):
    conn = get_db()
    now = body.updated_at or datetime.utcnow().isoformat()
    result = conn.execute(
        "UPDATE notes SET title=?, content=?, updated_at=? WHERE id=? AND user_id=? AND deleted=0",
        (body.title, body.content, now, note_id, user_id)
    )
    if result.rowcount == 0:
        conn.close()
        raise HTTPException(404, "Note not found")
    _set_note_tags(conn, note_id, user_id, body.tags)
    conn.commit()
    tags = _fetch_note_tags(conn, note_id)
    row = conn.execute("SELECT * FROM notes WHERE id=?", (note_id,)).fetchone()
    conn.close()
    return {**dict(row), "tags": tags}

@app.delete("/notes/{note_id}", status_code=204)
def delete_note(note_id: str, user_id: str = Depends(get_current_user)):
    conn = get_db()
    conn.execute(
        "UPDATE notes SET deleted=1, updated_at=? WHERE id=? AND user_id=?",
        (datetime.utcnow().isoformat(), note_id, user_id)
    )
    conn.commit()
    conn.close()

# ── Sync route ────────────────────────────────────────────────────────────────
@app.post("/sync")
def sync(body: SyncRequest, user_id: str = Depends(get_current_user)):
    """
    Bidirectional sync:
      1. Client pushes local changes (new/updated notes).
      2. Server returns all server-side changes since last_sync.
    Last-write-wins based on updated_at timestamp.
    """
    conn = get_db()
    conflicts = []

    # Push client changes
    for note in body.notes:
        note_id = note.id or str(uuid.uuid4())
        existing = conn.execute("SELECT * FROM notes WHERE id=? AND user_id=?",
                                (note_id, user_id)).fetchone()
        now = datetime.utcnow().isoformat()
        client_ts = note.updated_at or now

        if not existing:
            conn.execute(
                "INSERT INTO notes (id, user_id, title, content, created_at, updated_at) VALUES (?,?,?,?,?,?)",
                (note_id, user_id, note.title, note.content, now, client_ts)
            )
            _set_note_tags(conn, note_id, user_id, note.tags)
        else:
            # Last-write-wins
            if client_ts >= existing["updated_at"]:
                conn.execute(
                    "UPDATE notes SET title=?, content=?, updated_at=? WHERE id=?",
                    (note.title, note.content, client_ts, note_id)
                )
                _set_note_tags(conn, note_id, user_id, note.tags)
            else:
                conflicts.append(note_id)

    conn.commit()

    # Pull server changes since last_sync
    if body.last_sync:
        rows = conn.execute(
            "SELECT * FROM notes WHERE user_id=? AND updated_at > ? ORDER BY updated_at DESC",
            (user_id, body.last_sync)
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM notes WHERE user_id=? AND deleted=0 ORDER BY updated_at DESC",
            (user_id,)
        ).fetchall()

    server_notes = []
    for r in rows:
        note = dict(r)
        note["tags"] = _fetch_note_tags(conn, r["id"])
        server_notes.append(note)

    conn.close()
    return {
        "notes": server_notes,
        "conflicts": conflicts,
        "synced_at": datetime.utcnow().isoformat()
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)
