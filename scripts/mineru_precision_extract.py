from __future__ import annotations

import argparse
import io
import os
import time
import zipfile
from pathlib import Path
from urllib.parse import urlparse

import requests
from token_utils import get_valid_saved_token, is_token_expired, save_token


BASE_URL = "https://mineru.net"


def is_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def sanitize_name(name: str) -> str:
    return "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in name)


def auth_headers(token: str) -> dict[str, str]:
    return {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {token}",
    }


def resolve_token(args: argparse.Namespace) -> str:
    if args.token:
        if is_token_expired(args.token):
            raise SystemExit("The provided MinerU token is expired. Please provide a fresh token.")
        save_token(args.token, source="cli")
        return args.token

    env_token = os.environ.get("MINERU_API_TOKEN")
    if env_token:
        if is_token_expired(env_token):
            raise SystemExit("MINERU_API_TOKEN is expired. Please update it with a fresh token.")
        save_token(env_token, source="env")
        return env_token

    saved_token = get_valid_saved_token()
    if saved_token:
        return saved_token

    raise SystemExit(
        "MinerU token is required for precision mode. Provide --token, set MINERU_API_TOKEN, "
        "or save one with: python scripts/mineru_token_manager.py save --token YOUR_TOKEN"
    )


def create_url_task(source: str, args: argparse.Namespace) -> str:
    payload = {
        "url": source,
        "model_version": args.model,
        "language": args.language,
        "is_ocr": args.ocr,
        "enable_formula": args.enable_formula,
        "enable_table": args.enable_table,
        "page_ranges": args.page_ranges,
        "extra_formats": args.extra_formats.split(",") if args.extra_formats else [],
    }
    response = requests.post(
        f"{BASE_URL}/api/v4/extract/task",
        headers=auth_headers(args.token),
        json=payload,
        timeout=30,
    )
    response.raise_for_status()
    result = response.json()
    if result["code"] != 0:
        raise RuntimeError(result["msg"])
    return result["data"]["task_id"]


def create_local_file_task(source: Path, args: argparse.Namespace) -> str:
    payload = {
        "files": [
            {
                "name": source.name,
                "is_ocr": args.ocr,
                "data_id": sanitize_name(source.stem),
                "page_ranges": args.page_ranges,
            }
        ],
        "model_version": args.model,
        "language": args.language,
        "enable_formula": args.enable_formula,
        "enable_table": args.enable_table,
        "extra_formats": args.extra_formats.split(",") if args.extra_formats else [],
    }
    response = requests.post(
        f"{BASE_URL}/api/v4/file-urls/batch",
        headers=auth_headers(args.token),
        json=payload,
        timeout=30,
    )
    response.raise_for_status()
    result = response.json()
    if result["code"] != 0:
        raise RuntimeError(result["msg"])

    batch_id = result["data"]["batch_id"]
    upload_url = result["data"]["file_urls"][0]
    with source.open("rb") as handle:
        upload = requests.put(upload_url, data=handle, timeout=600)
        upload.raise_for_status()
    return batch_id


def wait_for_url_task(task_id: str, token: str, timeout: int, interval: float) -> dict:
    deadline = time.time() + timeout
    last_state = None
    while time.time() < deadline:
        response = requests.get(
            f"{BASE_URL}/api/v4/extract/task/{task_id}",
            headers=auth_headers(token),
            timeout=30,
        )
        response.raise_for_status()
        payload = response.json()
        data = payload["data"]
        state = data["state"]
        if state != last_state:
            print(f"[precision] state={state}")
            last_state = state
        if state == "done":
            return data
        if state == "failed":
            raise RuntimeError(data.get("err_msg") or "Precision extraction failed")
        time.sleep(interval)
    raise TimeoutError(f"Timed out waiting for task {task_id}")


def wait_for_batch_task(batch_id: str, token: str, timeout: int, interval: float) -> dict:
    deadline = time.time() + timeout
    last_state = None
    while time.time() < deadline:
        response = requests.get(
            f"{BASE_URL}/api/v4/extract-results/batch/{batch_id}",
            headers=auth_headers(token),
            timeout=30,
        )
        response.raise_for_status()
        payload = response.json()
        result_items = payload["data"]["extract_result"]
        data = result_items[0]
        state = data["state"]
        if state != last_state:
            print(f"[precision] state={state}")
            last_state = state
        if state == "done":
            return data
        if state == "failed":
            raise RuntimeError(data.get("err_msg") or "Precision extraction failed")
        time.sleep(interval)
    raise TimeoutError(f"Timed out waiting for batch {batch_id}")


def download_and_extract_zip(zip_url: str, output_dir: Path, stem: str) -> tuple[Path, Path]:
    response = requests.get(zip_url, timeout=300)
    response.raise_for_status()
    zip_path = output_dir / f"{stem}.precision.zip"
    zip_path.write_bytes(response.content)

    extract_dir = output_dir / f"{stem}.precision"
    extract_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        archive.extractall(extract_dir)
    return zip_path, extract_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="Run MinerU precision extraction for a paper PDF.")
    parser.add_argument("--input", required=True, help="Local PDF path or URL")
    parser.add_argument("--token", help="MinerU API token; falls back to MINERU_API_TOKEN")
    parser.add_argument("--output-dir", default=".", help="Directory to save zip and extracted results")
    parser.add_argument("--model", default="vlm", choices=["pipeline", "vlm", "MinerU-HTML"], help="MinerU model version")
    parser.add_argument("--language", default="ch", help="Document language")
    parser.add_argument("--page-ranges", default="", help="Optional page ranges, for example 1-10")
    parser.add_argument("--ocr", action="store_true", help="Enable OCR")
    parser.add_argument("--enable-table", action=argparse.BooleanOptionalAction, default=True, help="Enable table parsing")
    parser.add_argument("--enable-formula", action=argparse.BooleanOptionalAction, default=True, help="Enable formula parsing")
    parser.add_argument("--extra-formats", default="", help="Comma-separated extra formats, for example docx,html")
    parser.add_argument("--timeout", type=int, default=900, help="Polling timeout in seconds")
    parser.add_argument("--poll-interval", type=float, default=3.0, help="Polling interval in seconds")
    args = parser.parse_args()
    args.token = resolve_token(args)

    output_dir = Path(args.output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    source = args.input
    if is_url(source):
        task_id = create_url_task(source, args)
        result = wait_for_url_task(task_id, args.token, args.timeout, args.poll_interval)
        zip_url = result["full_zip_url"]
        stem = sanitize_name(Path(urlparse(source).path).stem or "precision_result")
        print(f"[precision] task_id={task_id}")
    else:
        source_path = Path(source).expanduser().resolve()
        if not source_path.exists():
            raise FileNotFoundError(source_path)
        batch_id = create_local_file_task(source_path, args)
        result = wait_for_batch_task(batch_id, args.token, args.timeout, args.poll_interval)
        zip_url = result["full_zip_url"]
        stem = sanitize_name(source_path.stem)
        print(f"[precision] batch_id={batch_id}")

    zip_path, extract_dir = download_and_extract_zip(zip_url, output_dir, stem)
    print(f"[precision] zip_url={zip_url}")
    print(f"[precision] zip_saved={zip_path}")
    print(f"[precision] extracted={extract_dir}")


if __name__ == "__main__":
    main()
