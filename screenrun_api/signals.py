from __future__ import annotations

import fnmatch
import os
from pathlib import Path
from typing import Dict, List

SKIP_DIRS = {".git", "node_modules", "bin", "obj", "target", ".gradle", ".idea"}
SNIPPET_ALLOW = [
    "README*",
    "package.json",
    "package-lock.json",
    "pom.xml",
    "build.gradle",
    "build.gradle.kts",
    "settings.gradle*",
    "gradlew",
    "gradlew.bat",
    "*.sln",
    "*.csproj",
    "global.json",
    "Directory.Build.props",
]
MAX_DEPTH = 3
MAX_LINES = 200
MAX_BYTES = 20 * 1024


def _depth(path: Path, base: Path) -> int:
    return len(path.relative_to(base).parts)


def collect_signals(repo_path: Path) -> Dict:
    tree: List[str] = []
    snippets: List[Dict] = []

    for root, dirs, files in os.walk(repo_path):
        root_path = Path(root)
        rel_root = root_path.relative_to(repo_path)
        depth = len(rel_root.parts)
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and depth < MAX_DEPTH]
        if depth <= MAX_DEPTH:
            for name in files:
                rel_file = rel_root / name if rel_root != Path(".") else Path(name)
                tree.append(rel_file.as_posix())
                if any(fnmatch.fnmatch(name, pattern) for pattern in SNIPPET_ALLOW):
                    file_path = root_path / name
                    try:
                        content = file_path.read_text(encoding="utf-8", errors="ignore")
                    except Exception:
                        continue
                    snippet = content[:MAX_BYTES]
                    lines = snippet.splitlines()
                    snippet = "\n".join(lines[:MAX_LINES])
                    snippets.append({"path": rel_file.as_posix(), "content": snippet})
    return {"tree": sorted(tree), "snippets": snippets}
