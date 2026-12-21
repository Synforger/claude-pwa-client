"""The table of repositories behind the reference links of Deck (`scripts/deck_ref_repos.py`): it is written from a manifest's
`repos.toml`, and a word of the table that names no repository of it is refused."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts import deck_ref_repos as script

MANIFEST = """
[[repo]]
name = "tool-a"
url = "git@github.com:Org/tool-a.git"

[[repo]]
name = "tool-b"
url = "https://github.com/Org/tool-b"

[[repo]]
name = "local-only"
url = ""
"""


def module(refs: dict) -> str:
    return "// kept\n" + "export default " + json.dumps(refs) + "\n"


@pytest.fixture
def files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    manifest = tmp_path / "repos.toml"
    manifest.write_text(MANIFEST, encoding="utf-8")
    refs = tmp_path / "refRepos.js"
    refs.write_text(module({"words": {"a": "tool-a"}, "repos": {}}), encoding="utf-8")
    monkeypatch.setattr(script, "REFS_FILE", refs)
    return manifest, refs


def test_writes_the_github_name_of_each_repository_and_keeps_the_words(files: tuple[Path, Path]) -> None:
    manifest, refs = files
    assert script.main(["--manifest", str(manifest)]) == 0
    header, written = script.split_module(refs.read_text(encoding="utf-8"))
    assert header == "// kept\n"
    assert written == {"words": {"a": "tool-a"}, "repos": {"tool-a": "Org/tool-a", "tool-b": "Org/tool-b"}}


def test_check_says_whether_the_file_is_what_the_manifest_says(files: tuple[Path, Path]) -> None:
    manifest, _ = files
    assert script.main(["--manifest", str(manifest), "--check"]) == 1
    assert script.main(["--manifest", str(manifest)]) == 0
    assert script.main(["--manifest", str(manifest), "--check"]) == 0


def test_refuses_a_word_that_names_no_repository_and_writes_nothing(files: tuple[Path, Path], capsys: pytest.CaptureFixture[str]) -> None:
    manifest, refs = files
    refs.write_text(module({"words": {"a": "tool-a", "b": "gone"}, "repos": {}}), encoding="utf-8")
    before = refs.read_text(encoding="utf-8")
    assert script.main(["--manifest", str(manifest)]) == 1
    assert "b" in capsys.readouterr().err
    assert refs.read_text(encoding="utf-8") == before
