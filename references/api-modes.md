# MinerU API Modes For Paper Reading

## Purpose

This reference keeps only the API details needed for reading paper PDFs with Python `requests`.

## Flash mode

Use flash mode for quick Markdown-only extraction with no token.

Endpoints:

- URL input: `POST https://mineru.net/api/v1/agent/parse/url`
- Local file input:
  1. `POST https://mineru.net/api/v1/agent/parse/file`
  2. `PUT <file_url>` with file bytes
  3. Poll `GET https://mineru.net/api/v1/agent/parse/{task_id}`

Properties:

- No token required
- Single file only
- Up to 10 MB
- Up to 20 pages
- Returns Markdown via CDN link after polling

Useful fields for create requests:

- `language`
- `page_range`
- `enable_table`
- `enable_formula`
- `is_ocr`

Useful fields in result:

- `data.state`
- `data.markdown_url`
- `data.err_msg`

## Precision mode

Use precision mode for richer extraction and better fidelity.

Endpoints:

- URL input:
  1. `POST https://mineru.net/api/v4/extract/task`
  2. Poll `GET https://mineru.net/api/v4/extract/task/{task_id}`
- Local file input:
  1. `POST https://mineru.net/api/v4/file-urls/batch`
  2. `PUT` file bytes to returned signed URL
  3. Poll `GET https://mineru.net/api/v4/extract-results/batch/{batch_id}`

Properties:

- Token required
- Supports richer output bundle
- Up to 200 MB
- Up to 600 pages
- Supports `pipeline`, `vlm`, and `MinerU-HTML`

Useful fields for create requests:

- `model_version`
- `language`
- `enable_table`
- `enable_formula`
- `is_ocr`
- `extra_formats`
- `page_ranges`

Useful fields in result:

- `data.state`
- `data.full_zip_url`
- `data.err_msg`

For local file precision mode, the API returns `batch_id` and `file_urls`. Uploading the file starts the downstream extraction automatically.

## Practical recommendations

- Start with `flash` for most paper-reading tasks.
- Move to `precision` if the paper has important formulas, complex tables, multi-column layout, or if `flash` output is too lossy.
- Use `vlm` by default in precision mode for papers unless the user specifically prefers `pipeline`.
