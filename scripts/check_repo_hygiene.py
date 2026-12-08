#!/usr/bin/env python3
"""
Repository Hygiene and Sanitization Validator
Adapted from APOO-USP (RaFeltrim) Gold Standard repository for:
revolucoes-industriais-rag-knn

This script performs comprehensive pre-commit and CI/CD validation to ensure:
1. No untracked or tracked sensitive environment files (.env) exist in git.
2. Internal pipeline cache directories (e.g., graphify/cache/) are excluded.
3. Heavy binary media (.mp4) are not committed to git-tracking.
4. Tracked Markdown and code files contain no hardcoded personal local paths
   (such as C:\\Users\\... or file:// URI schemes).
"""

import os
import re
import subprocess
import sys
from pathlib import Path
from typing import List

# Configuration Rules
FORBIDDEN_TRACKED_PATTERNS = [
    r"(^|/)\.env$",
    r"(^|/)graphify/cache/.*",
    r".*\.mp4$",
]

LEAKED_PATH_PATTERNS = [
    (r"[a-zA-Z]:\\(?:Users|users)\\[^\\\"\'\s<>]+", "Windows User Directory (C:\\Users\\...)"),
    (r"file" + r":///[^\s\"\'<>]+", "Local File URI (" + "file:" + "///)"),
]

SCANNABLE_EXTENSIONS = {
    ".py", ".md", ".json", ".yaml", ".yml", ".toml",
    ".rst", ".sh", ".bash", ".txt", ".ipynb",
}

IGNORED_DIRS = {".git", ".venv", "venv", "env", "__pycache__", "node_modules"}


def get_git_tracked_files(repo_root: Path) -> List[str]:
    """Retrieve all files tracked by git in the repository."""
    try:
        result = subprocess.run(
            ["git", "ls-files"],
            cwd=repo_root,
            capture_output=True,
            text=True,
            check=True,
        )
        tracked = [f.strip() for f in result.stdout.splitlines() if f.strip()]
        if tracked:
            return [
                f for f in tracked
                if not any(part in IGNORED_DIRS for part in Path(f).parts)
            ]
    except (subprocess.SubprocessError, FileNotFoundError):
        pass

    # Fallback if git binary is unavailable or no tracked files exist yet
    files = []
    for root, dirs, filenames in os.walk(repo_root):
        dirs[:] = [d for d in dirs if d not in IGNORED_DIRS]
        for filename in filenames:
            rel_path = os.path.relpath(os.path.join(root, filename), repo_root)
            files.append(rel_path.replace(os.sep, "/"))
    return files


def check_forbidden_files(tracked_files: List[str]) -> List[str]:
    """Identify tracked files matching strictly forbidden patterns."""
    violations = []
    compiled_patterns = [re.compile(p, re.IGNORECASE) for p in FORBIDDEN_TRACKED_PATTERNS]

    for file_path in tracked_files:
        normalized_path = file_path.replace("\\", "/")
        for pattern in compiled_patterns:
            if pattern.search(normalized_path):
                violations.append(f"Forbidden tracked file found: {file_path}")
                break
    return violations


def check_file_content_leaks(repo_root: Path, tracked_files: List[str]) -> List[str]:
    """Scan tracked Markdown and code files for hardcoded personal paths."""
    violations = []
    compiled_leak_patterns = [
        (re.compile(pattern, re.IGNORECASE), desc)
        for pattern, desc in LEAKED_PATH_PATTERNS
    ]

    for rel_path in tracked_files:
        file_path = repo_root / rel_path
        if file_path.suffix.lower() not in SCANNABLE_EXTENSIONS:
            continue

        if not file_path.is_file():
            continue

        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                for line_idx, line in enumerate(f, start=1):
                    for pattern, desc in compiled_leak_patterns:
                        matches = pattern.findall(line)
                        for match in matches:
                            violations.append(
                                f"{rel_path}:{line_idx} - Leaked {desc}: '{match}'"
                            )
        except OSError as e:
            violations.append(f"Could not read {rel_path}: {e}")

    return violations


def run_hygiene_check() -> int:
    """Execute all hygiene validations and report status."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    repo_root = Path(__file__).resolve().parents[1]

    print("=" * 72)
    print(" APOO-USP Standard Repository Hygiene Checker")
    print(" Target: revolucoes-industriais-rag-knn")
    print(f" Root:   {repo_root}")
    print("=" * 72)

    tracked_files = get_git_tracked_files(repo_root)
    print(f"[*] Found {len(tracked_files)} tracked files to evaluate.")

    # 1. Check forbidden tracked artifacts
    file_violations = check_forbidden_files(tracked_files)

    # 2. Check source content for path leakage
    content_violations = check_file_content_leaks(repo_root, tracked_files)

    all_violations = file_violations + content_violations

    if all_violations:
        print("\n[!] HYGIENE VIOLATIONS DETECTED:\n")
        for violation in all_violations:
            print(f"  - {violation}")
        print("\nRepository check failed. Resolve the violations above prior to pushing.")
        return 1

    print("\n[✓] All hygiene checks passed successfully.")
    print("    - No .env files tracked.")
    print("    - No graphify/cache/ artifacts found.")
    print("    - No .mp4 binaries tracked in git index.")
    print("    - No hardcoded local machine paths detected in source/markdown.")
    print("=" * 72)
    return 0


if __name__ == "__main__":
    sys.exit(run_hygiene_check())
