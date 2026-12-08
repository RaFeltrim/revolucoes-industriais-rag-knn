#!/usr/bin/env python3
"""
CI Link Integrity Validator
Adapted from APOO-USP (RaFeltrim) Gold Standard repository patterns.
Target: revolucoes-industriais-rag-knn

Features:
- Discovers tracked Markdown files using git index.
- Parses inline Markdown links: [text](url).
- Excludes external URIs (http/https/mailto/ftp).
- Verifies physical existence of relative target paths.
- Validates internal section headings/slugs within markdown files.
- Ensures referenced files are tracked in git (guards against untracked local additions).
- Enforces strict non-zero exit code to halt CI/CD pipelines upon failure.
"""

import re
import subprocess
import sys
import unicodedata
import urllib.parse
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

# Regex pattern to match standard Markdown links: [text](url "optional title")
# Ignores images when preceded by !
MARKDOWN_LINK_REGEX = re.compile(
    r'(?<!!)\[(?P<text>[^\]]*)\]\((?P<url>[^\s\)]+)(?:\s+["\'].*?["\'])?\)'
)

# Regex to match image references specifically: ![alt](url "optional title")
IMAGE_LINK_REGEX = re.compile(
    r'!\[(?P<alt>[^\]]*)\]\((?P<url>[^\s\)]+)(?:\s+["\'].*?["\'])?\)'
)

# Ignored URL schemes
EXTERNAL_SCHEMES = ("http://", "https://", "mailto:", "ftp://", "irc:", "tel:")


def get_git_tracked_files(repo_root: Path) -> Set[Path]:
    """Retrieve all files tracked by git in the repository."""
    try:
        result = subprocess.run(
            ["git", "ls-files"],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            check=True,
        )
        tracked = {
            (repo_root / line.strip()).resolve()
            for line in result.stdout.splitlines()
            if line.strip()
        }
        return tracked
    except (subprocess.CalledProcessError, FileNotFoundError) as err:
        print(f"[-] Warning: Failed to execute 'git ls-files': {err}", file=sys.stderr)
        return set()


def slugify_heading(heading: str) -> str:
    """Generate GitHub-compatible anchor slugs from heading text."""
    heading = heading.strip().lower()
    heading = unicodedata.normalize("NFC", heading)
    heading = re.sub(r"[^\w\s-]", "", heading)
    heading = re.sub(r"\s", "-", heading)
    return heading


def extract_headings_from_file(file_path: Path) -> Set[str]:
    """Extract all markdown header anchor slugs from a given markdown file."""
    if not file_path.exists() or not file_path.is_file():
        return set()

    slugs: Set[str] = set()
    try:
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if line.startswith("#"):
                    content = line.lstrip("#").strip()
                    if content:
                        slugs.add(slugify_heading(content))
    except Exception as e:
        print(f"[-] Error reading headers from {file_path}: {e}", file=sys.stderr)

    return slugs


def parse_markdown_links(content: str) -> List[Tuple[int, str]]:
    """Return a list of (line_number, raw_url) extracted from markdown content."""
    links: List[Tuple[int, str]] = []
    lines = content.splitlines()

    for line_idx, line in enumerate(lines, start=1):
        for match in MARKDOWN_LINK_REGEX.finditer(line):
            links.append((line_idx, match.group("url").strip()))
        for match in IMAGE_LINK_REGEX.finditer(line):
            links.append((line_idx, match.group("url").strip()))

    return links


def validate_file_links(
    source_file: Path,
    repo_root: Path,
    tracked_files: Set[Path],
    headings_cache: Dict[Path, Set[str]],
) -> List[str]:
    """Validate relative links inside a single markdown file."""
    errors: List[str] = []

    try:
        with open(source_file, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()
    except Exception as err:
        return [f"{source_file}: Failed to read file: {err}"]

    links = parse_markdown_links(content)

    for line_no, raw_url in links:
        # Strip query parameters if present
        url_without_query = raw_url.split("?")[0]
        parsed_url = urllib.parse.unquote(url_without_query)

        # Ignore external domains or protocol-relative URLs
        if parsed_url.startswith(EXTERNAL_SCHEMES) or parsed_url.startswith("//"):
            continue

        # Split file path from anchor
        if "#" in parsed_url:
            path_part, anchor_part = parsed_url.split("#", 1)
        else:
            path_part, anchor_part = parsed_url, None

        target_file: Optional[Path] = None

        # Intra-document anchor validation
        if not path_part:
            if anchor_part:
                if source_file not in headings_cache:
                    headings_cache[source_file] = extract_headings_from_file(source_file)
                if anchor_part not in headings_cache[source_file]:
                    errors.append(
                        f"{source_file}:{line_no} -> Local anchor '#{anchor_part}' not found in document"
                    )
            continue

        # Absolute repo-relative path (/path/to/file)
        if path_part.startswith("/"):
            target_file = (repo_root / path_part.lstrip("/")).resolve()
        else:
            # Relative path from source file's directory
            target_file = (source_file.parent / path_part).resolve()

        # Check physical file existence
        if not target_file.exists():
            errors.append(
                f"{source_file}:{line_no} -> Target does not exist: '{path_part}' (resolved: {target_file})"
            )
            continue

        # Git tracking verification
        if tracked_files and target_file not in tracked_files:
            is_tracked = any(
                str(t).startswith(str(target_file)) for t in tracked_files
            )
            if not is_tracked:
                errors.append(
                    f"{source_file}:{line_no} -> Target file exists but is NOT tracked in git: '{path_part}'"
                )

        # Validate anchor in target markdown file if specified
        if anchor_part and target_file.suffix.lower() == ".md":
            if target_file not in headings_cache:
                headings_cache[target_file] = extract_headings_from_file(target_file)

            if anchor_part not in headings_cache[target_file]:
                errors.append(
                    f"{source_file}:{line_no} -> Anchor '#{anchor_part}' not found in target '{target_file.name}'"
                )

    return errors


def main() -> int:
    """Execution entry point."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    print("=" * 80)
    print(" APOO-USP CI: Relative Markdown Link Integrity & Tracking Verification")
    print(" Repository Target: revolucoes-industriais-rag-knn")
    print("=" * 80)

    repo_root = Path(__file__).resolve().parents[1]

    tracked_files = get_git_tracked_files(repo_root)
    if tracked_files:
        print(f"[*] Indexed {len(tracked_files)} files tracked by git.")
    else:
        print("[!] Warning: Running outside git or git tracking empty. Untracked file checks may be skipped.")

    if tracked_files:
        md_files = [f for f in tracked_files if f.suffix.lower() == ".md"]
    else:
        md_files = list(repo_root.rglob("*.md"))

    md_files = [
        f for f in md_files
        if not any(part in (".git", "venv", ".venv", "node_modules", "dist", "build") for part in f.parts)
    ]

    print(f"[*] Found {len(md_files)} markdown documents to validate.")

    headings_cache: Dict[Path, Set[str]] = {}
    all_errors: List[str] = []

    for md_file in sorted(md_files):
        errors = validate_file_links(md_file, repo_root, tracked_files, headings_cache)
        if errors:
            all_errors.extend(errors)

    print("-" * 80)
    if all_errors:
        print(f"[FAIL] Link validation failed with {len(all_errors)} error(s):\n")
        for err in all_errors:
            print(f"  • {err}")
        print("\nCI Gatekeeper: Commit rejected. Fix broken or untracked links before pushing.")
        return 1

    print("[SUCCESS] All relative Markdown links, anchors, and tracked targets are valid.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
