from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

import httpx
import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from collection_collectors.github import GitHubCollector
from collection_collectors.stackoverflow import StackOverflowCollector, load_yaml


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Collect the formal-study GitHub and Stack Overflow source frames."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("doctor", help="Check credential presence and validity safely.")

    for name in ("github", "stackoverflow", "all"):
        command = subparsers.add_parser(name)
        command.add_argument("--max-items", type=int)
        command.add_argument("--snapshot-date")
        if name in {"github", "all"}:
            command.add_argument(
                "--repo",
                action="append",
                help="Repository full name; repeat to select several. Default: all configured.",
            )
            command.add_argument(
                "--comments-mode", choices=("all", "none"), default=None
            )
        if name in {"stackoverflow", "all"}:
            command.add_argument("--cache-only", action="store_true")
    return parser.parse_args()


def load_config() -> dict[str, Any]:
    return load_yaml(ROOT / "config" / "study.yaml")


def doctor() -> int:
    statuses: dict[str, str] = {}
    github_token = os.getenv("GITHUB_TOKEN")
    if not github_token:
        statuses["GITHUB_TOKEN"] = "missing"
    else:
        try:
            response = httpx.get(
                "https://api.github.com/user",
                headers={
                    "Authorization": f"Bearer {github_token}",
                    "Accept": "application/vnd.github+json",
                    "X-GitHub-Api-Version": "2022-11-28",
                },
                timeout=20,
            )
            statuses["GITHUB_TOKEN"] = "valid" if response.status_code < 400 else "invalid"
        except httpx.HTTPError:
            statuses["GITHUB_TOKEN"] = "invalid"

    stack_key = os.getenv("STACKEXCHANGE_KEY")
    if not stack_key:
        statuses["STACKEXCHANGE_KEY"] = "missing (optional; lower quota)"
    else:
        try:
            response = httpx.get(
                "https://api.stackexchange.com/2.3/info",
                params={"site": "stackoverflow", "key": stack_key},
                timeout=20,
            )
            statuses["STACKEXCHANGE_KEY"] = (
                "valid" if response.status_code < 400 else "invalid"
            )
        except httpx.HTTPError:
            statuses["STACKEXCHANGE_KEY"] = "invalid"
    print(json.dumps(statuses, ensure_ascii=False, indent=2))
    return 0 if statuses.get("GITHUB_TOKEN") != "invalid" and statuses.get("STACKEXCHANGE_KEY") != "invalid" else 1


def collect_github(args: argparse.Namespace, settings: dict[str, Any]) -> dict[str, Any]:
    token = os.getenv("GITHUB_TOKEN")
    if not token:
        raise RuntimeError("GITHUB_TOKEN is missing; put it in the local .env file")
    study = settings["study"]
    repositories = yaml.safe_load(
        (ROOT / "config" / "repositories.yaml").read_text(encoding="utf-8")
    )["repositories"]
    selected = set(args.repo or [])
    names = [row["full_name"] for row in repositories if not selected or row["full_name"] in selected]
    unknown = selected - set(names)
    if unknown:
        raise ValueError(f"Unknown repositories: {', '.join(sorted(unknown))}")
    collector = GitHubCollector(
        token,
        ROOT,
        str(study["date_from"]),
        str(study["date_to"]),
        args.snapshot_date or str(study["snapshot_date"]),
    )
    results: list[dict[str, Any]] = []
    try:
        for name in names:
            path, audit = collector.collect_repository(
                name,
                limit=args.max_items,
                comments_mode=args.comments_mode or settings["github"]["comments_mode"],
            )
            results.append({"path": str(path.relative_to(ROOT)), **audit})
    finally:
        collector.close()
    manifest = {
        "source": "github",
        "date_from": str(study["date_from"]),
        "date_to": str(study["date_to"]),
        "snapshot_date": args.snapshot_date or str(study["snapshot_date"]),
        "repositories": results,
    }
    write_manifest(ROOT / "state" / "manifests" / "github_collection.json", manifest)
    return manifest


def collect_stackoverflow(
    args: argparse.Namespace, settings: dict[str, Any]
) -> dict[str, Any]:
    study = settings["study"]
    terms = load_yaml(ROOT / "config" / "stackoverflow_terms_v2.yaml")
    reviewed_tags = json.loads(
        (ROOT / "config" / "stackoverflow_reviewed_tags.json").read_text(encoding="utf-8")
    )["include"]
    collector = StackOverflowCollector(
        ROOT,
        os.getenv("STACKEXCHANGE_KEY"),
        args.snapshot_date or str(study["snapshot_date"]),
        max_pages_per_slice=int(settings["stackoverflow"]["max_pages_per_slice"]),
        cache_only=args.cache_only,
    )
    try:
        path, audit = collector.collect(terms, reviewed_tags, max_items=args.max_items)
    finally:
        collector.close()
    manifest = {
        "source": "stackoverflow",
        "date_from": str(terms["date_from"]),
        "date_to": str(terms["date_to"]),
        "snapshot_date": args.snapshot_date or str(study["snapshot_date"]),
        "path": str(path.relative_to(ROOT)),
        "terms_version": terms["version"],
        "reviewed_tags_version": json.loads(
            (ROOT / "config" / "stackoverflow_reviewed_tags.json").read_text(encoding="utf-8")
        )["version"],
        **audit,
    }
    write_manifest(
        ROOT / "state" / "manifests" / "stackoverflow_collection.json", manifest
    )
    return manifest


def write_manifest(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    os.replace(temporary, path)


def main() -> int:
    load_dotenv(ROOT / ".env")
    args = parse_args()
    if args.command == "doctor":
        return doctor()
    settings = load_config()
    result: dict[str, Any] = {}
    if args.command in {"github", "all"}:
        result["github"] = collect_github(args, settings)
    if args.command in {"stackoverflow", "all"}:
        result["stackoverflow"] = collect_stackoverflow(args, settings)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

