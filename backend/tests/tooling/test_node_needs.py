"""Which node tools a change runs (`scripts/ci/node_needs.py`, said by `scripts/ci/node_tools.py`): none for a backend change
alone, the frontend's for a frontend file, contracts:check for what it reads or writes, the extension's for vscode/, all for a
run of everything.

The plans are those `related_tests.choose` makes for a repository of the files named below, as the gates make them."""
from __future__ import annotations

import pytest

from scripts.ci import node_tools, related_tests
from scripts.ci.node_needs import NodeNeeds, node_needs
from scripts.ci.python_imports import build_graph

BACKEND_FILE = "backend/machine_load/machine_sample.py"
BACKEND_TEST = "backend/tests/machine_load/test_machine_sample.py"
RULES = related_tests.Rules(
    shares_everything=lambda path: path in {"Taskfile.yml", "frontend/package.json"},
    needs_no_test=lambda path: path.endswith(".md"),
)
FACTS = related_tests.Facts(
    backend_tests=frozenset({BACKEND_TEST}),
    frontend_tests=frozenset({"frontend/tests/chat/send.test.jsx"}),
    contract_rows=(),
    import_graph=build_graph({BACKEND_FILE: "", BACKEND_TEST: f"import {BACKEND_FILE[:-3].replace('/', '.')}\n"}),
    test_texts={},
)
NONE = NodeNeeds(frontend=False, contracts=False, vscode=False)


def needs(*changes: str, exists=lambda path: True) -> NodeNeeds:
    return node_needs(related_tests.choose(changes, RULES, lambda: FACTS), exists)


def test_a_backend_change_alone_runs_no_node_tool():
    plan = related_tests.choose((BACKEND_FILE,), RULES, lambda: FACTS)
    assert plan.backend_files and not plan.frontend_related_to
    assert node_needs(plan, lambda path: True) == NONE
    assert not node_needs(plan, lambda path: True).any()


@pytest.mark.parametrize("path", ["README.md", "docs/internals/verification.md", "backend/tests/contracts.txt", "tests/e2e/a.spec.js",
                                  "backend/_other.py", "scripts/ci/run_tests.py", "shell/ios/App.swift"])
def test_a_document_a_table_a_scenario_and_a_python_or_swift_file_run_no_node_tool(path):
    assert needs(path) == NONE


@pytest.mark.parametrize("path", ["frontend/src/chat/send.jsx", "frontend/src/chat/style.css", "frontend/tests/chat/send.test.jsx"])
def test_a_frontend_source_a_style_or_a_test_runs_the_frontend_s_tools_only(path):
    assert needs(path) == NodeNeeds(frontend=True, contracts=False, vscode=False)


def test_a_frontend_file_vitest_does_not_read_runs_every_frontend_test():
    assert needs("frontend/index.html") == NodeNeeds(frontend=True, contracts=False, vscode=False)


def test_eslint_runs_for_a_changed_script_that_exists_and_not_for_one_the_change_deleted():
    plan = related_tests.Plan(changes=("frontend/src/gone.js",))
    assert not node_needs(plan, lambda path: False).frontend
    assert node_needs(plan, lambda path: True).frontend
    assert node_needs(related_tests.Plan(changes=("frontend/eslint.config.js",)), lambda path: False).frontend


@pytest.mark.parametrize("path", ["contracts/schema/sse-events.yaml", "contracts/codegen/gen-types.mjs", "backend/_generated/events.py"])
def test_what_contracts_check_reads_or_writes_runs_it(path):
    assert needs(path).contracts


def test_the_generated_types_of_the_frontend_run_contracts_check_and_the_frontend():
    assert needs("frontend/src/contracts/sse-events.ts") == NodeNeeds(frontend=True, contracts=True, vscode=False)


def test_a_vscode_file_runs_the_extension_s_tools_only():
    assert needs("vscode/src/extension.ts") == NodeNeeds(frontend=False, contracts=False, vscode=True)


def test_a_shared_path_and_a_run_of_everything_run_every_node_tool():
    assert needs("Taskfile.yml") == NodeNeeds(True, True, True)
    assert needs("frontend/package.json") == NodeNeeds(True, True, True)
    assert node_needs(related_tests.everything_plan("by hand"), lambda path: True) == NodeNeeds(True, True, True)


def test_the_tool_prints_true_or_false_for_each_answer(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(node_tools, "load_plan", lambda root: related_tests.choose(("contracts/schema/a.yaml",), RULES, lambda: FACTS))
    answers = {}
    for tool in ("node", "frontend", "contracts"):
        assert node_tools.main([tool]) == 0
        answers[tool] = capsys.readouterr().out.strip()
    assert answers == {"node": "true", "frontend": "false", "contracts": "true"}
