# Notes App

A cross-device notes app with a **FastAPI sync server** and a **PyQt6 desktop client**.

## Features

- ✏️ Create, edit, delete notes with **Markdown** support and live preview
- 🏷️ **Tags** — add tags to notes, filter sidebar by tag
- 🔍 **Full-text search** across titles and content
- 🔐 **User authentication** (JWT, bcrypt passwords)
- ⇄ **Bidirectional sync** — last-write-wins, works offline, queues pending changes
- 🎨 Polished dark UI with syntax highlighting

---

## Quick Start

### 1. Run the Server

```bash
cd server
pip install -r requirements.txt
python server.py
```

The API runs at `http://localhost:8000`.  
Swagger docs: `http://localhost:8000/docs`

**Environment variables (optional):**
| Variable | Default | Description |
|---|---|---|
| `SECRET_KEY` | `change-me-in-production-please` | JWT signing key — **change this in production** |
| `DB_PATH` | `notes.db` | SQLite database path |

### 2. Run the Desktop Client

```bash
cd client
pip install -r requirements.txt
python client.py
```

On first launch you'll see a sign-in dialog. Enter your server URL, register an account, and you're in.

---

## Project Structure

```
notes-app/
├── server/
│   ├── server.py          # FastAPI server
│   └── requirements.txt
└── client/
    ├── client.py          # PyQt6 desktop app
    └── requirements.txt
```

---

## API Overview

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/auth/register` | Create account |
| POST | `/auth/login` | Get JWT token |
| GET | `/notes` | List notes (supports `?search=` and `?tag=`) |
| POST | `/notes` | Create note |
| PUT | `/notes/{id}` | Update note |
| DELETE | `/notes/{id}` | Soft-delete note |
| GET | `/tags` | List tags |
| POST | `/tags` | Create tag |
| DELETE | `/tags/{id}` | Delete tag |
| POST | `/sync` | Bidirectional sync |

---

## Keyboard Shortcuts

| Shortcut | Action |
|----------|--------|
| `Ctrl+N` | New note |
| `Ctrl+S` | Save now |
| `Ctrl+Shift+S` | Sync with server |

---

## Deploying the Server

For a real deployment, run behind a reverse proxy (nginx) with HTTPS and set `SECRET_KEY` to a random 32+ character string:

```bash
SECRET_KEY=$(openssl rand -hex 32) uvicorn server:app --host 0.0.0.0 --port 8000
```

The SQLite database is fine for personal/small-team use. For larger scale, swap the `sqlite3` calls for SQLAlchemy + PostgreSQL.
