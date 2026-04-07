from __future__ import annotations

import argparse
import time
from pathlib import Path
from urllib.parse import urlparse

import requests


BASE_URL = "https://mineru.net"


def is_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def sanitize_name(name: str) -> str:
    return "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in name)


def wait_for_flash_result(task_id: str, timeout: int, interval: float) -> dict:
    deadline = time.time() + timeout
    last_state = None
    while time.time() < deadline:
        response = requests.get(f"{BASE_URL}/api/v1/agent/parse/{task_id}", timeout=30)
        response.raise_for_status()
        payload = response.json()
        data = payload["data"]
        state = data["state"]
        if state != last_state:
            print(f"[flash] state={state}")
            last_state = state
        if state == "done":
            return data
        if state == "failed":
            raise RuntimeError(data.get("err_msg") or "Flash extraction failed")
        time.sleep(interval)
    raise TimeoutError(f"Timed out waiting for task {task_id}")


def save_markdown(markdown_url: str, output_path: Path) -> Path:
    response = requests.get(markdown_url, timeout=60)
    response.raise_for_status()
    output_path.write_text(response.text, encoding="utf-8")
    return output_path


def create_url_task(source: str, args: argparse.Namespace) -> str:
    payload = {
        "url": source,
        "language": args.language,
        "page_range": args.page_range,
        "enable_table": args.enable_table,
        "is_ocr": args.ocr,
        "enable_formula": args.enable_formula,
    }
    response = requests.post(f"{BASE_URL}/api/v1/agent/parse/url", json=payload, timeout=30)
    response.raise_for_status()
    result = response.json()
    if result["code"] != 0:
        raise RuntimeError(result["msg"])
    return result["data"]["task_id"]


def create_file_task(source: Path, args: argparse.Namespace) -> str:
    payload = {
        "file_name": source.name,
        "language": args.language,
        "page_range": args.page_range,
        "enable_table": args.enable_table,
        "is_ocr": args.ocr,
        "enable_formula": args.enable_formula,
    }
    response = requests.post(f"{BASE_URL}/api/v1/agent/parse/file", json=payload, timeout=30)
    response.raise_for_status()
    result = response.json()
    if result["code"] != 0:
        raise RuntimeError(result["msg"])

    task_id = result["data"]["task_id"]
    upload_url = result["data"]["file_url"]
    with source.open("rb") as handle:
        upload = requests.put(upload_url, data=handle, timeout=300)
        upload.raise_for_status()
    return task_id


def main() -> None:
    parser = argparse.ArgumentParser(description="Run MinerU flash extraction for a paper PDF.")
    parser.add_argument("--input", required=True, help="Local PDF path or URL")
    parser.add_argument("--output-dir", default=".", help="Directory to save the markdown result")
    parser.add_argument("--output-name", help="Override output markdown filename")
    parser.add_argument("--language", default="ch", help="Document language")
    parser.add_argument("--page-range", default="", help="Optional page range, for example 1-10")
    parser.add_argument("--ocr", action="store_true", help="Enable OCR")
    parser.add_argument("--enable-table", action=argparse.BooleanOptionalAction, default=True, help="Enable table parsing")
    parser.add_argument("--enable-formula", action=argparse.BooleanOptionalAction, default=True, help="Enable formula parsing")
    parser.add_argument("--timeout", type=int, default=300, help="Polling timeout in seconds")
    parser.add_argument("--poll-interval", type=float, default=2.0, help="Polling interval in seconds")
    args = parser.parse_args()

    output_dir = Path(args.output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    source = args.input
    if is_url(source):
        task_id = create_url_task(source, args)
        stem = sanitize_name(Path(urlparse(source).path).stem or "flash_result")
    else:
        source_path = Path(source).expanduser().resolve()
        if not source_path.exists():
            raise FileNotFoundError(source_path)
        task_id = create_file_task(source_path, args)
        stem = sanitize_name(source_path.stem)

    result = wait_for_flash_result(task_id, args.timeout, args.poll_interval)
    markdown_url = result["markdown_url"]
    output_name = args.output_name or f"{stem}.flash.md"
    output_path = output_dir / output_name
    save_markdown(markdown_url, output_path)

    print(f"[flash] task_id={task_id}")
    print(f"[flash] markdown_url={markdown_url}")
    print(f"[flash] saved={output_path}")


if __name__ == "__main__":
    main()
