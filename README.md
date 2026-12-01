# AI Research Lab — Lesson 8: Durable Local AI Agents with Controlled Tools

A persistent, local document-research CLI agent featuring structured planning, allowlisted read-only file tools, SQLite state checkpointing and audit logging, resumable execution, and an explicit human approval gate before publishing Markdown reports. Runs offline in deterministic **mock** mode (standard library only) or with a local **Ollama** model (`http://127.0.0.1:11434`).

> See [README_LESSON_8.md](README_LESSON_8.md) for the full architecture walkthrough, prompt-injection tests, and research exercises.

## Architecture

```text
CLI Task ─▶ SQLite Run Created ─▶ Planner (Ollama / Mock)
                                       │ JSON plan (allowlisted filenames only)
                                       ▼
Run Planned ─▶ Safe File Reader (workspace/input/ only, read-only, hash-checked)
                                       │
                                       ▼
Run Observed ─▶ Analyst (Ollama / Mock) ─▶ Markdown Draft (SQLite)
                                       │
                                       ▼
Pending Approval ─▶ Human Review (`review`) ─▶ Explicit `approve` ─▶ workspace/reports/<id>.md
```

## Key Features

- **Constrained File Access**: Reads only small UTF-8 `.txt`, `.md`, `.csv`, or `.json` files directly inside `workspace/input/`; blocks path traversal, symlinks, and oversized files.
- **SQLite Persistence & Audit Trail**: Tracks run phases, plans, source SHA-256 hashes, draft reports, and timestamped events in `workspace/agent_state.sqlite`.
- **Resumable Execution (`resume`)**: Safely resumes interrupted runs while re-verifying source file hashes.
- **Human-in-the-Loop Gate (`review`, `approve`)**: No report is written to `workspace/reports/` until explicitly approved, and existing reports are never silently overwritten.
- **Offline Test Suite (`tests/test_agent_lab.py`)**: Automated unit tests covering safety boundaries, persistence, and workflow states.

## Project Structure

```text
.
├── agent_lab.py              # CLI agent (init, run, resume, review, approve, history)
├── tests/
│   └── test_agent_lab.py     # Automated unit tests (offline)
├── samples/                  # Sample input documents (if present)
├── README_LESSON_8.md        # Detailed Lesson 8 lab instructions
└── .gitignore
```

## Quickstart (Offline Mock Mode)

No external Python packages are required.

```powershell
py agent_lab.py init
py -m unittest discover -s tests -v
py agent_lab.py run --provider mock --task "Analyze the local AI research project brief"
```

Review and approve using the printed `RUN ID`:

```powershell
py agent_lab.py review --id YOUR_ID
py agent_lab.py approve --id YOUR_ID
py agent_lab.py history
```

## Usage with Local Ollama

1. Pull and serve a local model in Ollama (`127.0.0.1:11434`):

```powershell
ollama pull qwen2.5:1.5b
```

2. Run the agent against documents in `workspace/input/`:

```powershell
py agent_lab.py run --provider ollama --model qwen2.5:1.5b --task "Identify the project requirements, risks, and testable next steps from the two input documents"
```

## Security & Limitations

- Local SQLite drafts are stored in plaintext—do not place sensitive personal data, passwords, or Aadhaar numbers in `workspace/input/`.
- Prompt instructions alone do not prevent prompt injection; enforcement relies on hard-coded file-access restrictions and the manual approval gate.

## References

- [Ollama Generate API](https://docs.ollama.com/api/generate)
- [Ollama Qwen2.5 Models](https://ollama.com/library/qwen2.5)
