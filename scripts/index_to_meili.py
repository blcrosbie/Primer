
#!/usr/bin/env python3
import argparse, os, json, re
from pathlib import Path
from typing import Dict, Any, List
import requests

def parse_frontmatter(text: str):
    fm = {}
    body = text
    if text.startswith("---"):
        try:
            _, rest = text.split("---", 1)
            fm_block, body = rest.split("---", 1)
            for line in fm_block.splitlines():
                if ":" in line:
                    k,v = line.split(":",1)
                    fm[k.strip()] = v.strip().strip('"')
        except Exception:
            body = text
    return fm, body.strip()

def doc_chunks(path: Path, body: str):
    chunks = []
    import re as _re
    parts = _re.split(r"\n(?=##\s)", "\n"+body)
    if len(parts) <= 1:
        parts = [body]
    for i, part in enumerate(parts):
        title = ""
        m = _re.match(r"\n?##\s+(.*)", part.strip())
        if m:
            title = m.group(1).strip()
        chunks.append({
            "id": f"{path.as_posix()}#{i}",
            "path": path.as_posix(),
            "section": title,
            "content": part.strip()
        })
    return chunks

def index_dir(vault: Path, meili_url: str, api_key: str, index_name="notes"):
    headers = {"X-Meili-API-Key": api_key} if api_key else {}
    idx_url = f"{meili_url}/indexes/{index_name}"
    r = requests.get(idx_url, headers=headers)
    if r.status_code == 404:
        requests.post(f"{meili_url}/indexes", headers=headers, json={"uid": index_name, "primaryKey": "id"})
    docs = []
    for p in vault.rglob("*.md"):
        if ".obsidian" in p.parts:
            continue
        text = p.read_text(encoding="utf-8", errors="ignore")
        fm, body = parse_frontmatter(text)
        base = {
            "id": p.as_posix(),
            "path": p.as_posix(),
            "title": fm.get("title") or p.stem,
            "tags": fm.get("tags",""),
            "body": body,
        }
        for ch in doc_chunks(p, body):
            d = base.copy()
            d.update(ch)
            docs.append(d)
    if docs:
        requests.post(f"{meili_url}/indexes/{index_name}/documents?primaryKey=id", headers=headers, json=docs)
        print(f"Indexed {len(docs)} docs into {index_name}")
    else:
        print("No markdown files found.")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault", required=True, help="Path to Obsidian vault")
    ap.add_argument("--meili", default="http://localhost:7700", help="Meilisearch URL")
    ap.add_argument("--key", default="", help="Meilisearch master key")
    args = ap.parse_args()
    vault = Path(os.path.expandvars(args.vault)).expanduser().resolve()
    index_dir(vault, args.meili, args.key)

if __name__ == "__main__":
    main()
