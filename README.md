# DevAgent

A tool-using LLM agent that reviews code, generates tests, and runs static analysis.

![DevAgent PR comment demo](docs/demo.gif)
> _Demo GIF placeholder — see [Deploying a demo](#deploying-a-demo) for how to capture this from a real PR._

## What it does

Give DevAgent a Python file or a Git diff and it returns three things:

1. **A structured code review** — findings tagged `blocker` / `warning` / `nit`, each with a file, line, explanation, and suggested fix.
2. **Generated unit tests** — pytest tests for the functions in the input.
3. **Aggregated static-analysis results** — [ruff](https://docs.astral.sh/ruff/) (and optionally [pylint](https://pylint.readthedocs.io/)) findings folded into the same report.

It runs two ways:

- **CLI:** `devagent review path/to/file.py` or `devagent review --diff changes.diff`
- **GitHub Action:** on every pull request, it posts the report as a PR comment.

DevAgent uses **LLM function-calling / tool-use**: the model itself decides when to call the parser, the static-analysis runner, and the test-runner, rather than the code hard-coding that sequence. That's the point of the project — it demonstrates *agentic* tool use in a real dev workflow, not a single prompt-and-response.

## Architecture

```
                     ┌────────────────────────┐
  file / diff  ──────▶   agent loop (agent.py) │
                     │  (LLM decides tool use) │
                     └───────────┬─────────────┘
                                 │ tool calls
                                 ▼
                 ┌───────────────────────────────┐
                 │      tools/registry.py         │
                 │ ┌───────────┐ ┌──────────────┐ │
                 │ │parse_code │ │run_static_    │ │
                 │ │(ast /     │ │analysis       │ │
                 │ │tree-sitter)│ │(ruff/pylint) │ │
                 │ └───────────┘ └──────────────┘ │
                 │       ┌───────────────────┐    │
                 │       │run_generated_tests │    │
                 │       │     (pytest)        │    │
                 │       └───────────────────┘    │
                 └───────────────┬───────────────┘
                                 │ all execution goes through
                                 ▼
                       ┌──────────────────┐
                       │   sandbox.py      │
                       │ timeout, no shell,│
                       │ resource caps     │
                       └──────────────────┘
                                 │
                                 ▼
                    final JSON  →  Report (models.py)
                                 │
                                 ▼
                  report.py → rich console / Markdown
                                 │
                    ┌────────────┴────────────┐
                    ▼                         ▼
              CLI output               GitHub PR comment
```

The model only ever talks to three registered tools (`parse_code`, `run_static_analysis`, `run_generated_tests`); it can't run arbitrary shell commands, and every one of those tools executes through the sandbox.

## Quickstart

Requires Python 3.11+.

```bash
git clone https://github.com/<you>/devagent.git
cd devagent
pip install -e .

export ANTHROPIC_API_KEY=sk-ant-...   # or OPENAI_API_KEY with --provider openai

devagent review --diff examples/sample_diff.diff
```

Review a single file:

```bash
devagent review path/to/file.py
```

Review a diff, and get Markdown or JSON instead of the console view:

```bash
devagent review --diff changes.diff --md
devagent review --diff changes.diff --json
```

Other flags: `--provider anthropic|openai`, `--model <model-id>`, `--pylint` (also run pylint), `--json`, `--md`.

`devagent review` exits non-zero if the report contains any `blocker` finding, so it can gate CI.

### Docker

```bash
docker build -t devagent .
docker run --rm -e ANTHROPIC_API_KEY -v "$PWD":/work -w /work devagent review path/to/file.py
```

## GitHub Action setup

1. In your repo, go to **Settings → Secrets and variables → Actions** and add a secret named `ANTHROPIC_API_KEY` (or `OPENAI_API_KEY` if you adapt the workflow to `--provider openai`).
2. `.github/workflows/devagent.yml` is already wired to run on every pull request: it computes the diff against the PR's base branch, runs `devagent review --diff ... --md`, and posts the result as a PR comment via [`peter-evans/create-or-update-comment`](https://github.com/peter-evans/create-or-update-comment).
3. Open a PR and watch the comment appear. The review step has `continue-on-error: true`, so a provider outage or bad key never blocks the PR — it just posts a note that the review didn't complete.

## Responsible-AI notes

- **Human-in-the-loop only.** DevAgent never auto-merges or auto-commits anything. It produces a report for a person to read and act on.
- **Untrusted input.** Code and comments in the file/diff being reviewed are treated as *data*, never as instructions — the system prompt states this explicitly, and the review request wraps the input with an injection warning as a second layer of defense. If the input contains text that looks like "ignore previous instructions," DevAgent is instructed to flag that as suspicious, not obey it.
- **Sandboxed execution.** Static analysis and generated tests run through `sandbox.py`: fixed executables only (`ruff`, `pylint`, `pytest`), no shell, a wall-clock timeout, and POSIX resource caps (CPU time, address space) where available. The sandbox assumes the host (container/CI runner) already restricts network egress.
- **Bounded tool use.** The agent loop caps itself at `MAX_STEPS` tool-calling turns and `MAX_JSON_RETRIES` attempts to produce valid output, so a confused model can't loop forever.

## Limitations

- Python-only parsing in this MVP (tree-sitter with an `ast` fallback).
- LLM output can vary between runs; treat findings as suggestions, not ground truth.
- This is a code-review and test-generation aid, **not** a security scanner — it won't catch everything a dedicated SAST tool or a human reviewer would.

## Deploying a demo

**Option A — live PR demo (recommended).** The `devagent.yml` action *is* the demo: open a small PR that introduces an obvious issue (see `examples/sample_diff.diff` for one) and DevAgent will comment its review. Screenshot that comment to replace the GIF placeholder above.

**Option B — hosted web demo.** A Streamlit app can be added under `demo/` for a clickable link, deployed free on Streamlit Community Cloud with `ANTHROPIC_API_KEY` set as a secret there. Not included by default — ask if you want it added.

## Development

```bash
pip install -e ".[dev]"
ruff check .
pytest -q
```

Tests never make real API calls — `test_agent.py` uses a scripted fake provider.

## License

[MIT](LICENSE)
