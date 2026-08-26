import re
from pathlib import Path
from typing import List, Dict

TOKEN_RE = re.compile(r"[A-Za-z0-9_./:-]+")

def tokens(text: str):
    return set(x.lower() for x in TOKEN_RE.findall(text))

def build_chunks(kb_root: str) -> List[Dict]:
    chunks = []
    for path in sorted(Path(kb_root).rglob("*.md")):
        text = path.read_text(encoding="utf-8")
        sections = re.split(r"\n\s*---\s*\n", text)
        for i, section in enumerate(sections):
            section = section.strip()
            if not section:
                continue
            headings = re.findall(r"^#{1,6}\s+(.+)$", section, flags=re.M)
            chunks.append({
                "id": f"{path.name}:{i}",
                "path": str(path),
                "heading": headings[-1] if headings else path.stem,
                "text": section,
            })
    return chunks

def retrieve(query: str, chunks: List[Dict], top_k: int = 3) -> List[Dict]:
    q = tokens(query)
    if not q:
        return []
    scored = []
    for c in chunks:
        ct = tokens(c["text"])
        overlap = len(q & ct)
        exact_error = any(x.startswith("err_") or x.endswith("_expired") or "mismatch" in x
                          for x in q if len(x) > 6)
        boost = 5 if exact_error and any(x in c["text"].lower() for x in q if len(x) > 6) else 0
        score = overlap / max(1, len(q)) + boost
        if score > 0:
            scored.append((score, c))
    scored.sort(key=lambda x: (-x[0], x[1]["id"]))
    return [c | {"score": round(s, 4)} for s, c in scored[:top_k]]
