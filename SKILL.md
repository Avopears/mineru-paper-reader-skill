---
name: mineru-paper-reader
description: Parse and read research papers or other document PDFs with MinerU over HTTP APIs using Python requests. Use when Codex needs a reliable paper-reading workflow for local PDFs or PDF URLs, and should choose between fast no-auth Markdown extraction (`flash`) and token-based high-precision extraction (`precision`) with richer layout/assets.
---

# MinerU Paper Reader

Use this skill to turn paper PDFs into readable Markdown with MinerU's HTTP APIs.

Prefer `flash` when the goal is quick reading or summarization. Prefer `precision` when the paper has complex layout, formulas, tables, or figures that should be preserved more faithfully.

## Quick mode choice

- Use `flash` for a fast first pass, quick literature reading, and no-token workflows.
- Use `precision` when the paper is important enough to justify a token and asynchronous polling.
- Use `flash` for local files up to 10 MB and 20 pages.
- Use `precision` for larger PDFs, scanned documents, or when the user wants the zip bundle with `full.md`, JSON, and assets.

## Workflow

1. Decide whether the input is a local file or a URL.
2. Choose `flash` or `precision`.
3. Run the matching helper script from `scripts/`.
4. Read the saved Markdown result first.
5. For `precision`, inspect the downloaded zip and extracted `full.md` when richer structure is needed.

## Scripts

- `scripts/mineru_flash_extract.py`
  Use for no-auth parsing of a local PDF or PDF URL. Saves Markdown directly.
- `scripts/mineru_precision_extract.py`
  Use for token-based parsing of a local PDF or PDF URL. Polls until done, downloads the result zip, and extracts it. It reads the token in this order: `--token` -> `MINERU_API_TOKEN` -> saved local token file.
- `scripts/mineru_token_manager.py`
  Use to save, inspect, or clear the MinerU token used by precision mode.

Both scripts require `requests` in the Python environment.

## Typical commands

### Flash mode, local PDF

```powershell
python scripts/mineru_flash_extract.py --input "C:\path\paper.pdf" --output-dir .\out
```

### Flash mode, URL

```powershell
python scripts/mineru_flash_extract.py --input "https://example.com/paper.pdf" --output-dir .\out
```

### Precision mode, local PDF

```powershell
python scripts/mineru_token_manager.py save --token "YOUR_TOKEN"
python scripts/mineru_precision_extract.py --input "C:\path\paper.pdf" --output-dir .\out
```

### Precision mode, URL

```powershell
python scripts/mineru_token_manager.py save --token "YOUR_TOKEN"
python scripts/mineru_precision_extract.py --input "https://example.com/paper.pdf" --output-dir .\out --model vlm
```

### Token status

```powershell
python scripts/mineru_token_manager.py status
```

### Clear saved token

```powershell
python scripts/mineru_token_manager.py clear
```

## What to do after parsing

- Read the saved Markdown and summarize the paper by section.
- Search the Markdown for keywords like `method`, `experiment`, `ablation`, `kernel`, or `appendix`.
- If `flash` loses too much structure, rerun with `precision`.
- If the paper is scanned, enable OCR in the precision script.

## Notes

- MinerU APIs are asynchronous. The helper scripts already handle polling.
- `precision` requires a MinerU token.
- Precision mode should behave like this:
  - If a valid saved token exists, use it silently.
  - If no token is saved, ask the user for a token, save it with `scripts/mineru_token_manager.py save`, then continue.
  - If the saved token is expired, ask the user for a fresh token and save the replacement.
- Saved tokens are stored at `~/.codex/state/mineru-paper-reader/token.json`.
- `flash` does not require a token but has tighter size/page limits.
- For detailed endpoint behavior and payload fields, read `references/api-modes.md`.
