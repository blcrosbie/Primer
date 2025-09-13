
# Vibe MCP + Obsidian Starter

A batteries‑included starter to centralize your AI chat highlights into an Obsidian vault, with local search and optional sync — all runnable via Docker Compose.

## What you get

- **Obsidian vault skeleton** (PARA + daily notes + templates)
- **MCP Obsidian server** container (for Claude/Cursor/etc.) via Docker MCP image
- **Meilisearch** (fast local full‑text search + built‑in web UI at `http://localhost:7700`)
- **Qdrant (optional)** vector DB placeholder for embeddings
- **CouchDB (optional)** for Obsidian LiveSync (self‑hosted sync across devices)
- **Scripts** to import ChatGPT/Claude exports into structured Markdown, and index notes into Meilisearch

> Note on Obsidian UI: Obsidian itself is a desktop app; you’ll run it natively on macOS/Windows and point it at the vault folder this project manages. The containers add search/index/sync/MCP around that local folder.

---

## Prereqs

- Docker Desktop (Windows/macOS) or Docker Engine (Linux)
- Obsidian desktop app
- (Recommended) **Local REST API** Obsidian community plugin enabled, get its API key
- (Optional) **Obsidian LiveSync** plugin if you want to sync via CouchDB
- Python 3.10+ for helper scripts

---

## Quick start

1) **Clone & prepare env**

```bash
git clone https://github.com/yourname/vibe-mcp-obsidian-starter.git
cd vibe-mcp-obsidian-starter
cp .env.example .env
```

Edit `.env`:

- **Windows**: set `VAULT_DIR=D:\VibeVault` and `DATA_DIR=D:\VibeData` (ensure D: is shared in Docker Desktop → Settings → Resources → File sharing).
- **macOS/Linux**: set `VAULT_DIR=/Users/<you>/VibeVault` and `DATA_DIR=/Users/<you>/VibeData`.

Also set:
- `OBSIDIAN_API_KEY` from the **Local REST API** plugin
- `MEILI_MASTER_KEY` to any strong secret
- `COUCHDB_USER/COUCHDB_PASSWORD` if using LiveSync

2) **Bring services up**

```bash
docker compose up -d
```

Services:
- Meilisearch → http://localhost:7700 (use `MEILI_MASTER_KEY`)
- Qdrant (optional) → http://localhost:6333
- CouchDB (optional) → http://localhost:5984/_utils
- MCP Obsidian server (no UI; used by MCP clients)

3) **Point Obsidian at the vault**

Open Obsidian → "Open folder as vault" → select the folder you put in `VAULT_DIR`. The repo ships a skeleton structure you can expand.

4) **Wire up MCP (two easy paths)**

- **Docker Desktop MCP Catalog** (simplest): Add the “Obsidian” MCP server in Docker Desktop (Catalog). It will use the container you’re running and your `OBSIDIAN_*` env.  
- **Claude/Cursor/VS Code manually**: Follow your client’s docs to add an MCP server. The container we run is `mcp/obsidian` and expects `OBSIDIAN_API_KEY`, `OBSIDIAN_HOST`, `OBSIDIAN_PORT` (we default host to `host.docker.internal` and port `27124`).

5) **Import chat exports into Obsidian**

- Export **ChatGPT** data (Settings → Data Controls → Export). Unzip, copy `conversations.json` into `imports/chatgpt/`.
- Export **Claude** (Desktop: Settings → Export all). Drop JSON files into `imports/claude/`.

Then run:

```bash
python scripts/chat_export_to_obsidian.py --vault "%VAULT_DIR%" --chatgpt imports/chatgpt --claude imports/claude
```

It creates timestamped Markdown notes under `0-Inbox/LLM Imports/` using consistent frontmatter and auto‑highlights (simple heuristics for “success” and code snippets).

6) **Index your notes into Meilisearch**

```bash
python scripts/index_to_meili.py --vault "%VAULT_DIR%" --meili http://localhost:7700 --key "$MEILI_MASTER_KEY"
```

Open http://localhost:7700 and search.

---

## Repo layout

```
.
├─ compose.yml
├─ .env.example
├─ README.md
├─ scripts/
│  ├─ chat_export_to_obsidian.py
│  └─ index_to_meili.py
├─ imports/
│  ├─ chatgpt/     # put ChatGPT export here (conversations.json)
│  └─ claude/      # put Claude exports here (JSON files)
└─ vault/          # your Obsidian vault (bind-mounted)
   ├─ 0-Inbox/
   │  └─ LLM Imports/
   ├─ 1-Projects/
   ├─ 2-Areas/
   ├─ 3-Resources/
   ├─ 4-Archive/
   ├─ _templates/
   │  ├─ daily-note.md
   │  ├─ chat-highlight.md
   │  └─ code-howto.md
   └─ README.md
```

---

## Windows path tips

- Use **double backslashes** in `.env` (e.g., `D:\Primer\VibeVault`).
- Ensure the drive (D:) is shared to Docker in Desktop settings.
- If bind-mounts are flaky on Windows, switch to **named volumes** as a fallback, but note they live inside Docker’s VM storage rather than on D:.

---

## LiveSync (optional)

If you install the **Obsidian LiveSync** plugin on your devices, point it at CouchDB:

- URL: `http://localhost:5984`
- Database name: set in the plugin (e.g., `obsidian`)
- User/pass: from your `.env`

---

## Duplicate to a server later

All persistent data is in your host folders (`VAULT_DIR`, `DATA_DIR`). Copy those folders to a server (or mount via SMB/NFS) and run the same `compose.yml` there.

---

## Security

- Meilisearch is protected by `MEILI_MASTER_KEY` (do not expose it publicly).
- CouchDB is behind a username/password; add a reverse proxy + TLS if exposing beyond localhost.
- MCP servers are powerful: be mindful of what tools are enabled and what data they can access.
