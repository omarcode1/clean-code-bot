"""CLI entry point for Clean Code Bot."""

from __future__ import annotations

from pathlib import Path
from typing import Literal, cast

import click

from clean_code_bot import __version__
from clean_code_bot.core.refactorer import RefactorInput, refactor_source
from clean_code_bot.core.security import (
    PromptInjectionError,
    SourceTooLargeError,
    validate_and_sanitize_source,
)


def _output_path_for(input_path: Path) -> Path:
    return input_path.with_name(f"{input_path.stem}.refined{input_path.suffix}")


@click.command(context_settings={"help_option_names": ["-h", "--help"]})
@click.version_option(__version__, prog_name="clean-code")
@click.option(
    "--file",
    "file_path",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    required=True,
    help="Path to the Python file to refactor.",
)
@click.option(
    "--api-key",
    envvar="CLEAN_CODE_API_KEY",
    required=True,
    help="API key for the selected provider (or set CLEAN_CODE_API_KEY).",
)
@click.option(
    "--provider",
    type=click.Choice(["openai", "groq"], case_sensitive=False),
    required=True,
    help="LLM provider.",
)
@click.option(
    "--model",
    default=None,
    help="Optional model override (defaults: gpt-4o-mini / llama-3.3-70b-versatile).",
)
def cli(
    file_path: Path,
    api_key: str,
    provider: str,
    model: str | None,
) -> None:
    """Refactor a Python file using an LLM and write <name>.refined.py next to the input."""
    try:
        raw_text = file_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise click.ClickException(f"Failed to read file: {exc}") from exc

    try:
        sanitized = validate_and_sanitize_source(raw_text)
    except PromptInjectionError as exc:
        raise click.ClickException(str(exc)) from exc
    except SourceTooLargeError as exc:
        raise click.ClickException(str(exc)) from exc
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    prov = cast(Literal["openai", "groq"], provider.lower())
    payload: RefactorInput = {
        "source_code": sanitized.text,
        "api_key": api_key,
        "provider": prov,
        "model": model,
    }

    try:
        result = refactor_source(payload)
    except RuntimeError as exc:
        raise click.ClickException(str(exc)) from exc
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    out_path = _output_path_for(file_path)
    try:
        out_path.write_text(result["refined_code"] + "\n", encoding="utf-8")
    except OSError as exc:
        raise click.ClickException(f"Failed to write output: {exc}") from exc

    if sanitized.was_html_stripped:
        click.echo("Note: HTML-like fragments were stripped from input before sending to the API.", err=True)
    click.echo(f"Wrote refactored code to {out_path}")


def main() -> None:
    cli.main(prog_name="clean-code", standalone_mode=True)


if __name__ == "__main__":
    main()
