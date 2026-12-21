"""Keep the repository table of Deck's reference links in step with the platform manifest.

Deck writes a pull request or a commit as a number or a hash next to a word that names the repository (`client #735`).
`frontend/src/features/deck/refs/refRepos.js` (a module that exports one object) holds two tables: `repos` (a repository's name in the manifest -> its
GitHub `owner/repo`), which this script writes from the manifest's `repos.toml`, and `words` (a word a book uses for a
repository -> that repository's name), which a person keeps. The code of the screen reads the file and names no repository.

    python3 scripts/deck_ref_repos.py [--manifest PATH]   write `repos`, and refuse a word that names no repository
    python3 scripts/deck_ref_repos.py --check             exit 1 when the file is not what the manifest says

Run by hand when the manifest gains or loses a repository; `--check` is what a person runs before committing the file.
"""

import argparse
import json
import re
import sys
import tomllib
from pathlib import Path

REFS_FILE = Path(__file__).resolve().parent.parent / "frontend/src/features/deck/refs/refRepos.js"
DEFAULT_MANIFEST = Path.home() / "agent-platform/manifest/repos.toml"
GITHUB_URL = re.compile(r"^(?:git@github\.com:|https://github\.com/)(?P<slug>[^/]+/[^/]+?)(?:\.git)?$")


def github_slugs(manifest_path: Path) -> dict[str, str]:
    """The `owner/repo` of every repository of the manifest that sits on GitHub, by its name."""
    manifest = tomllib.loads(manifest_path.read_text(encoding="utf-8"))
    slugs = {}
    for repo in manifest["repo"]:
        match = GITHUB_URL.match(repo.get("url", ""))
        if match:
            slugs[repo["name"]] = match["slug"]
    return slugs


def split_module(text: str) -> tuple[str, dict]:
    """The comment before `export default` and the object it exports (written as JSON)."""
    header, _, body = text.partition("export default ")
    return header, json.loads(body)


def unknown_words(refs: dict) -> list[str]:
    """The words of the file that name a repository the file's `repos` does not hold."""
    return sorted(word for word, name in refs["words"].items() if name not in refs["repos"])


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    header, current = split_module(REFS_FILE.read_text(encoding="utf-8"))
    wanted = {"words": current["words"], "repos": dict(sorted(github_slugs(args.manifest).items()))}
    text = header + "export default " + json.dumps(wanted, ensure_ascii=False, indent=2) + "\n"

    bad = unknown_words(wanted)
    if bad:
        print(f"words naming no repository of the manifest: {', '.join(bad)}", file=sys.stderr)
        return 1
    if args.check:
        return 0 if REFS_FILE.read_text(encoding="utf-8") == text else 1
    REFS_FILE.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
