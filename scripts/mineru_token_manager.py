from __future__ import annotations

import argparse

from token_utils import clear_saved_token, format_token_status, save_token


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage the saved MinerU API token for mineru-paper-reader.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    save_parser = subparsers.add_parser("save", help="Save or replace the MinerU token")
    save_parser.add_argument("--token", required=True, help="MinerU API token")
    save_parser.add_argument("--source", default="manual", help="Optional source label")

    subparsers.add_parser("status", help="Show saved token status")
    subparsers.add_parser("clear", help="Delete the saved token")

    args = parser.parse_args()

    if args.command == "save":
        path = save_token(args.token, source=args.source)
        print(f"Saved MinerU token to {path}")
        print(format_token_status())
    elif args.command == "status":
        print(format_token_status())
    elif args.command == "clear":
        removed = clear_saved_token()
        print("Removed saved MinerU token." if removed else "No saved MinerU token found.")


if __name__ == "__main__":
    main()
