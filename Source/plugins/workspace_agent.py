import os
from pathlib import Path
from collections import Counter
from registry import jarvis_tool,schema
from config import ROOTS

@jarvis_tool('workspace_agent','Audit approved workspace by size and file type. Suggest cleanup without making changes.',
             schema(),'low')
def workspace_agent():
    sizes = Counter()
    rows = []
    skipped = 0
    for root in ROOTS:
        for base,dirs,files in os.walk(root,followlinks=False):
            def allowed(p):
                try:
                    return not p.is_symlink() and not (getattr(p.lstat(),'st_file_attributes',0)&1024) and p.resolve().is_relative_to(root)
                except (OSError,RuntimeError):
                    return False
            dirs[:] = [d for d in dirs if allowed(Path(base)/d)]
            for name in files:
                p = Path(base)/name
                try:
                    if not allowed(p) or not p.is_file():
                        skipped += 1
                        continue
                    size = p.stat().st_size
                    sizes[p.suffix.lower() or 'no extension'] += size
                    rows.append((size,name[:120]))
                except OSError:
                    skipped += 1
                if len(rows)>=3000:
                    break
            if len(rows)>=3000:
                break
        if len(rows)>=3000:
            break
    return dict(files=len(rows),skipped=skipped,limited=len(rows)>=3000,total_bytes=sum(sizes.values()),
                largest_bytes=sorted(rows,reverse=True)[:6],types_bytes=sizes.most_common(8))

def parse(text: str):
    return None

