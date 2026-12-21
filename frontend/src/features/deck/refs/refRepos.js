// The repositories behind Deck's reference links. `words` is what a book writes before a pull request number or a commit hash
// (`client #735`) and the repository it names, kept by a person; `repos` is the GitHub `owner/repo` of each repository of the
// platform manifest, written by `scripts/deck_ref_repos.py` (its `--check` says whether this file is what the manifest says).
// Used by `refReader.js`.
export default {
  "words": {
    "client": "claude-pwa-client",
    "型": "agent-template",
    "上流の型": "personal-template",
    "repo の型": "personal-template",
    "器": "manifest",
    "番人": "guard-dispatcher",
    "資料の道具": "pptx-agent-maker"
  },
  "repos": {
    "agent-template": "Synforger/agent-template",
    "claude-code-statusline": "Synforger/claude-code-statusline",
    "claude-pwa-client": "Synforger/claude-pwa-client",
    "guard-dispatcher": "Synforger/guard-dispatcher",
    "manifest": "Synforger/agent-platform",
    "personal-template": "Synforger/personal-template",
    "pptx-agent-maker": "Synforger/pptx-agent-maker"
  }
}
