# Clean Code Bot

A small Python CLI that sends a Python source file to an LLM (OpenAI or Groq) with **chain-of-thought** instructions, then writes a refactored version next to the input as `<name>.refined.py`. The goal is cleaner structure, stronger typing, docstrings, and **SOLID**-oriented design—within the limits of what the model returns.

## Requirements

- **Python 3.10+**
- An API key for [OpenAI](https://platform.openai.com/) or [Groq](https://console.groq.com/)

## Project structure

```text
clean-code-bot/
├── pyproject.toml              # Package metadata, dependencies, `clean-code` console script
├── README.md                   # This file
└── clean_code_bot/
    ├── main.py                 # Click CLI: read file → validate → call refactorer → write output
    ├── requirements.txt        # Same runtime deps as pyproject (for `pip install -r`)
    ├── core/
    │   ├── refactorer.py       # OpenAI-compatible chat call, response parsing, API errors
    │   └── security.py # Prompt-injection checks, size limits, bleach sanitization
    ├── utils/
    │   └── prompt_templates.py  # System/user messages: ANALYZE → PLAN → EXECUTE + delimiters
    └── examples/
        ├── dirty_sample.py     # Messy example input
        └── clean_sample.py     # Placeholder docstring for an “after” baseline
```

## How the code fits together

1. **`main.py`** defines the `clean-code` command. It reads the target file as **text**, runs validation/sanitization, calls the refactorer, and writes the result to `stem.refined + suffix` (for example `foo.py` → `foo.refined.py`).
2. **`core/security.py`** rejects inputs that look like **prompt injection** (for example instruction-override phrases), enforces a maximum size, strips risky HTML-like content with **bleach**, and removes NUL bytes. User code is **never executed** locally—only passed as a string to the API.
3. **`utils/prompt_templates.py`** builds the **CoT** prompt: the model should produce **ANALYZE**, **PLAN**, then **EXECUTE**, with the final Python only between `<<<REFINED_PYTHON_BEGIN>>>` and `<<<REFINED_PYTHON_END>>>`.
4. **`core/refactorer.py`** uses the official **`openai`** Python client. For **Groq**, it sets `base_url` to Groq’s OpenAI-compatible endpoint. It handles rate limits, connection failures, and HTTP errors with clear `RuntimeError` messages. If delimiters are missing, it falls back to the last ` ```python ` fenced block, then to the full text.

## Setup

From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e .
```

Alternatively, install dependencies only (you would run the CLI with `python -m clean_code_bot.main` if the console script is not on your `PATH`):

```bash
pip install -r clean_code_bot/requirements.txt
```

## Configuration

- **API key**: Pass `--api-key`, or set the environment variable **`CLEAN_CODE_API_KEY`** (Click reads it automatically for that option).

## Run

Show help:

```bash
clean-code --help
```

Refactor the example file with OpenAI:

```bash
export CLEAN_CODE_API_KEY="sk-..."
clean-code --file clean_code_bot/examples/dirty_sample.py --provider openai
```

Same with Groq:

```bash
export CLEAN_CODE_API_KEY="gsk_..."
clean-code --file clean_code_bot/examples/dirty_sample.py --provider groq
```

Optional model override:

```bash
clean-code --file path/to/file.py --provider openai --model gpt-4o
```

**Output**: `path/to/file.refined.py` in the same directory as the input.

## Security notes

- Treat API keys like secrets; prefer environment variables over shell history.
- The tool blocks common **instruction-override** patterns in the source file before calling the API; this is a **heuristic**, not a guarantee against all abuses.
- Refactored output should be **reviewed and tested** before production use.

## License

Add a license file if you distribute this project.
