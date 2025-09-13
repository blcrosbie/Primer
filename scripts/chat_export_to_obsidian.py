
#!/usr/bin/env python3
import argparse, json, os, re, sys, time, pathlib, datetime
from typing import List, Dict, Any
from pathlib import Path

FRONTMATTER = """---
title: {title}
source: {source}
created: {created}
tags: [chat, import]
participants: {participants}
---
"""

HIGHLIGHTS_HDR = "\n## Auto-highlights\n"
TRANSCRIPT_HDR = "\n## Transcript\n"

CODE_BLOCK_RE = re.compile(r"```[\s\S]*?```", re.MULTILINE)

def write_note(vault_dir: Path, rel_path: str, content: str):
    p = vault_dir / rel_path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return p

def safe_slug(s: str) -> str:
    s = re.sub(r"[\\/*?:\"<>|]", "-", s).strip()
    return re.sub(r"\s+", " ", s)[:120]

def ts_iso(ts: float) -> str:
    try:
        return datetime.datetime.fromtimestamp(ts).isoformat()
    except Exception:
        return datetime.datetime.now().isoformat()

def highlight_heuristics(messages: List[Dict[str, Any]]) -> str:
    lines = []
    for m in messages:
        role = m.get("role") or m.get("author", {}).get("role", "")
        text = m.get("text") or m.get("content") or ""
        if isinstance(text, dict) and "parts" in text:
            text = "\n".join(str(p) for p in text["parts"])
        if not isinstance(text, str):
            continue
        lower = text.lower()
        if any(k in lower for k in ["it works", "working now", "fixed", "solved", "passed tests"]):
            lines.append(f"- ✅ {role}: {text[:200].strip()}")
        if "```" in text:
            lines.append(f"- 🔧 {role}: code block present")
    if not lines:
        lines.append("- (no obvious highlight; curate later)")
    return "\n".join(lines)

def flatten_chatgpt_conversation(conv: Dict[str, Any]) -> List[Dict[str, Any]]:
    mapping = conv.get("mapping", {})
    msgs = []
    for node in mapping.values():
        msg = node.get("message")
        if not msg: 
            continue
        role = msg.get("author", {}).get("role", "")
        created = msg.get("create_time") or msg.get("metadata", {}).get("timestamp")
        try:
            created_ts = float(created) if created else time.time()
        except Exception:
            created_ts = time.time()
        content = ""
        if isinstance(msg.get("content"), dict) and "parts" in msg["content"]:
            content = "\n\n".join([p for p in msg["content"]["parts"] if isinstance(p, str)])
        elif isinstance(msg.get("content"), str):
            content = msg["content"]
        else:
            content = json.dumps(msg.get("content", ""), ensure_ascii=False)
        msgs.append({"role": role or "unknown", "text": content, "created": created_ts})
    msgs.sort(key=lambda m: m["created"])
    return msgs

def import_chatgpt(chatgpt_path: Path):
    out = []
    if not chatgpt_path.exists():
        return out
    cjson = chatgpt_path / "conversations.json"
    if not cjson.exists():
        if chatgpt_path.name == "conversations.json":
            cjson = chatgpt_path
        else:
            return out
    data = json.loads(cjson.read_text(encoding="utf-8"))
    convs = data.get("conversations", data) if isinstance(data, dict) else data
    for conv in convs:
        title = conv.get("title") or "Untitled ChatGPT Conversation"
        created_ts = conv.get("create_time") or time.time()
        try:
            created_ts = float(created_ts)
        except Exception:
            created_ts = time.time()
        msgs = flatten_chatgpt_conversation(conv)
        out.append({
            "title": title,
            "created": created_ts,
            "source": "chatgpt",
            "participants": ["user","assistant"],
            "messages": msgs
        })
    return out

def import_claude(claude_path: Path):
    out = []
    if not claude_path.exists():
        return out
    files = []
    if claude_path.is_file() and claude_path.suffix.lower() == ".json":
        files = [claude_path]
    else:
        files = [p for p in claude_path.rglob("*.json")]
    for p in files:
        try:
            obj = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        title = obj.get("title") or obj.get("name") or p.stem
        created_ts = obj.get("created_at") or obj.get("create_time") or time.time()
        try:
            created_ts = float(created_ts) if isinstance(created_ts, (int,float,str)) else time.time()
        except Exception:
            created_ts = time.time()
        messages = []
        msgs = obj.get("messages") or obj.get("conversation") or []
        if isinstance(msgs, dict) and "messages" in msgs:
            msgs = msgs["messages"]
        for m in msgs:
            role = m.get("role") or m.get("author", {}).get("role","")
            text = m.get("text") or m.get("content") or ""
            if isinstance(text, list):
                text = "\n".join(str(x) for x in text)
            messages.append({"role": role or "unknown", "text": str(text), "created": created_ts})
        if messages:
            out.append({
                "title": title,
                "created": created_ts,
                "source": "claude",
                "participants": sorted(list({m["role"] for m in messages if m.get('role')})) or ["user","assistant"],
                "messages": messages
            })
    return out

def render_note(item):
    title = item["title"]
    created_iso = ts_iso(item["created"])
    participants = json.dumps(item.get("participants") or ["user","assistant"])
    header = FRONTMATTER.format(title=title, source=item["source"], created=created_iso, participants=participants)
    messages = item["messages"]
    highlights = highlight_heuristics(messages)
    transcript_lines = []
    for m in messages:
        role = m.get("role","?")
        text = (m.get("text","") or "").strip()
        transcript_lines.append(f"**{role}:**\n\n{text}\n")
    return header + HIGHLIGHTS_HDR + highlights + TRANSCRIPT_HDR + "\n".join(transcript_lines)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault", required=True, help="Path to Obsidian vault")
    ap.add_argument("--chatgpt", help="Path to ChatGPT export folder or conversations.json")
    ap.add_argument("--claude", help="Path to Claude export folder or json")
    args = ap.parse_args()

    vault_dir = Path(os.path.expandvars(args.vault)).expanduser().resolve()
    inbox_dir = vault_dir / "0-Inbox" / "LLM Imports"
    inbox_dir.mkdir(parents=True, exist_ok=True)

    items = []
    if args.chatgpt:
        items.extend(import_chatgpt(Path(args.chatgpt)))
    if args.claude:
        items.extend(import_claude(Path(args.claude)))

    count = 0
    for item in items:
        date_prefix = datetime.datetime.fromtimestamp(item["created"]).strftime("%Y-%m-%d")
        slug = safe_slug(item["title"] or "untitled")
        rel = f"0-Inbox/LLM Imports/{date_prefix} - {slug}.md"
        note = render_note(item)
        write_note(vault_dir, rel, note)
        count += 1

    print(f"Imported {count} conversations into {inbox_dir}")

if __name__ == "__main__":
    main()
