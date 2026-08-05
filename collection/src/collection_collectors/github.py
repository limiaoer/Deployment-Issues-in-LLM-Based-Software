from __future__ import annotations

import gzip
import json
import os
import random
import shutil
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

import httpx

API = "https://api.github.com"


class GitHubCollector:
    """Collect GitHub issues without filtering on labels, state, or responses."""

    def __init__(
        self,
        token: str,
        root: Path,
        date_from: str,
        date_to: str,
        snapshot_date: str,
    ) -> None:
        if not token:
            raise ValueError("GITHUB_TOKEN is missing")
        date.fromisoformat(snapshot_date)
        self.root = root
        self.date_from = date_from
        self.date_to = date_to
        self.snapshot_date = snapshot_date
        self.client = httpx.Client(
            timeout=60,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "llm-deployment-data-collection/1.0",
            },
        )

    def close(self) -> None:
        self.client.close()

    def _get(self, url: str, params: dict[str, Any] | None = None) -> httpx.Response:
        response: httpx.Response | None = None
        for attempt in range(6):
            try:
                response = self.client.get(url, params=params)
            except httpx.TransportError as exc:
                if attempt == 5:
                    raise RuntimeError("GitHub API transport failure after retries") from exc
                time.sleep(min(60, 2**attempt + random.random()))
                continue
            if response.status_code < 400:
                remaining = int(response.headers.get("x-ratelimit-remaining", "1"))
                if remaining == 0:
                    reset = int(response.headers.get("x-ratelimit-reset", "0"))
                    time.sleep(max(0, reset - int(time.time())) + 1)
                return response
            if response.status_code not in {403, 429, 500, 502, 503, 504}:
                raise RuntimeError(f"GitHub API HTTP {response.status_code}")
            remaining = int(response.headers.get("x-ratelimit-remaining", "1"))
            if remaining == 0 and response.headers.get("x-ratelimit-reset"):
                retry = max(
                    1,
                    int(response.headers["x-ratelimit-reset"]) - int(time.time()) + 1,
                )
            else:
                retry = float(
                    response.headers.get(
                        "retry-after", min(60, 2**attempt + random.random())
                    )
                )
            time.sleep(retry)
        status = response.status_code if response is not None else "unknown"
        raise RuntimeError(f"GitHub API HTTP {status} after retries")

    @staticmethod
    def _rate_headers(response: httpx.Response) -> dict[str, str]:
        return {
            key.lower(): value
            for key, value in response.headers.items()
            if key.lower().startswith(("x-ratelimit", "link"))
        }

    def _pages(
        self, url: str, params: dict[str, Any]
    ) -> Iterator[tuple[list[dict[str, Any]], dict[str, str]]]:
        page = 1
        while True:
            response = self._get(url, {**params, "per_page": 100, "page": page})
            items = response.json()
            yield items, self._rate_headers(response)
            if len(items) < 100:
                break
            page += 1

    def _all(self, url: str) -> list[dict[str, Any]]:
        return [item for page, _ in self._pages(url, {}) for item in page]

    def _search_window(
        self, full_name: str, start: date, end: date
    ) -> Iterator[tuple[list[dict[str, Any]], dict[str, str], str]]:
        query = f"repo:{full_name} is:issue created:{start.isoformat()}..{end.isoformat()}"
        response = self._get(
            f"{API}/search/issues",
            {
                "q": query,
                "sort": "created",
                "order": "asc",
                "per_page": 100,
                "page": 1,
            },
        )
        payload = response.json()
        total = int(payload.get("total_count", 0))
        if total > 1000 and start < end:
            midpoint = start + timedelta(days=(end - start).days // 2)
            yield from self._search_window(full_name, start, midpoint)
            yield from self._search_window(full_name, midpoint + timedelta(days=1), end)
            return
        if total > 1000:
            raise RuntimeError(
                f"GitHub search window exceeds 1000 results for {full_name} on {start}"
            )
        window = f"{start.isoformat()}..{end.isoformat()}"
        yield payload.get("items", []), self._rate_headers(response), window
        for page in range(2, (total + 99) // 100 + 1):
            page_response = self._get(
                f"{API}/search/issues",
                {
                    "q": query,
                    "sort": "created",
                    "order": "asc",
                    "per_page": 100,
                    "page": page,
                },
            )
            yield (
                page_response.json().get("items", []),
                self._rate_headers(page_response),
                window,
            )

    def _search_created_pages(
        self, full_name: str
    ) -> Iterator[tuple[list[dict[str, Any]], dict[str, str], str]]:
        cursor = date.fromisoformat(self.date_from).replace(day=1)
        final = date.fromisoformat(self.date_to)
        while cursor <= final:
            next_month = (cursor.replace(day=28) + timedelta(days=4)).replace(day=1)
            window_start = max(cursor, date.fromisoformat(self.date_from))
            window_end = min(next_month - timedelta(days=1), final)
            yield from self._search_window(full_name, window_start, window_end)
            cursor = next_month

    def _comment_pages(
        self, full_name: str, checkpoint_path: Path
    ) -> Iterator[tuple[list[dict[str, Any]], dict[str, str], str]]:
        checkpoint = (
            json.loads(checkpoint_path.read_text(encoding="utf-8"))
            if checkpoint_path.exists()
            else {}
        )
        if checkpoint.get("completed"):
            return
        cursor = checkpoint.get("cursor", f"{self.date_from}T00:00:00Z")
        first_page = int(checkpoint.get("next_page", 1))
        while True:
            advanced = False
            for page in range(first_page, 301):
                response = self._get(
                    f"{API}/repos/{full_name}/issues/comments",
                    {
                        "since": cursor,
                        "sort": "updated",
                        "direction": "asc",
                        "per_page": 100,
                        "page": page,
                    },
                )
                items = response.json()
                yield items, self._rate_headers(response), cursor
                if len(items) < 100:
                    checkpoint_path.write_text(
                        json.dumps(
                            {"completed": True, "cursor": cursor, "last_page": page},
                            indent=2,
                        ),
                        encoding="utf-8",
                    )
                    return
                if page == 300:
                    next_cursor = items[-1]["updated_at"]
                    if next_cursor <= cursor:
                        raise RuntimeError(
                            f"GitHub comment cursor did not advance for {full_name}"
                        )
                    cursor = next_cursor
                    first_page = 1
                    advanced = True
                checkpoint_path.write_text(
                    json.dumps(
                        {
                            "completed": False,
                            "cursor": cursor,
                            "next_page": 1 if page == 300 else page + 1,
                        },
                        indent=2,
                    ),
                    encoding="utf-8",
                )
            if not advanced:
                return

    @staticmethod
    def _read_jsonl(path: Path) -> list[dict[str, Any]]:
        if not path.exists():
            return []
        with path.open("r", encoding="utf-8") as handle:
            return [json.loads(line) for line in handle if line.strip()]

    def _collect_repository_bulk(
        self,
        full_name: str,
        shard: Path,
        partial: Path,
        seen_numbers: set[int],
        comments_mode: str,
    ) -> tuple[Path, dict[str, Any]]:
        issue_index = shard.with_suffix(shard.suffix + ".issue_index.partial.jsonl")
        comment_index = shard.with_suffix(shard.suffix + ".comments.partial.jsonl")
        comment_checkpoint = shard.with_suffix(shard.suffix + ".comments.cursor.json")
        indexed_issues = {row["number"]: row for row in self._read_jsonl(issue_index)}
        issue_pagination: list[dict[str, Any]] = []
        if comment_index.exists():
            issue_pagination.append(
                {
                    "kind": "issues",
                    "resumed_complete_index": True,
                    "accepted": len(indexed_issues),
                }
            )
        else:
            with issue_index.open("a", encoding="utf-8") as issue_file:
                for page_no, (items, headers, window) in enumerate(
                    self._search_created_pages(full_name), 1
                ):
                    accepted = 0
                    for issue in items:
                        created = issue["created_at"][:10]
                        if self.date_from <= created <= self.date_to and "pull_request" not in issue:
                            accepted += 1
                            if issue["number"] not in indexed_issues:
                                issue_file.write(json.dumps(issue, ensure_ascii=False) + "\n")
                                issue_file.flush()
                                os.fsync(issue_file.fileno())
                                indexed_issues[issue["number"]] = issue
                    issue_pagination.append(
                        {
                            "kind": "issues",
                            "page": page_no,
                            "created_window": window,
                            "api_count": len(items),
                            "accepted": accepted,
                            "headers": headers,
                        }
                    )
            comment_index.touch()

        indexed_comments = {row["id"]: row for row in self._read_jsonl(comment_index)}
        comment_pagination: list[dict[str, Any]] = []
        if comments_mode == "all":
            candidate_numbers = set(indexed_issues)
            with comment_index.open("a", encoding="utf-8") as comment_file:
                for page_no, (items, headers, cursor) in enumerate(
                    self._comment_pages(full_name, comment_checkpoint), 1
                ):
                    accepted = 0
                    for comment in items:
                        number = int(comment["issue_url"].rstrip("/").split("/")[-1])
                        if number in candidate_numbers:
                            accepted += 1
                            if comment["id"] not in indexed_comments:
                                comment_file.write(json.dumps(comment, ensure_ascii=False) + "\n")
                                comment_file.flush()
                                os.fsync(comment_file.fileno())
                                indexed_comments[comment["id"]] = comment
                    comment_pagination.append(
                        {
                            "kind": "comments",
                            "page": page_no,
                            "updated_since_cursor": cursor,
                            "api_count": len(items),
                            "accepted": accepted,
                            "headers": headers,
                        }
                    )

        comments_by_number: dict[int, list[dict[str, Any]]] = {}
        for comment in indexed_comments.values():
            number = int(comment["issue_url"].rstrip("/").split("/")[-1])
            comments_by_number.setdefault(number, []).append(comment)
        resumed_partial_records = len(seen_numbers)
        with partial.open("a", encoding="utf-8") as output:
            ordered_numbers = sorted(
                indexed_issues,
                key=lambda value: (indexed_issues[value]["created_at"], value),
            )
            for number in ordered_numbers:
                if number in seen_numbers:
                    continue
                issue = indexed_issues[number]
                output.write(
                    json.dumps(
                        {
                            "issue": issue,
                            "comments": sorted(
                                comments_by_number.get(number, []),
                                key=lambda row: row["created_at"],
                            ),
                            "timeline": [],
                            "timeline_collection_status": "deferred_until_post_screen_enrichment",
                            "collection_timestamp": datetime.now(timezone.utc).isoformat(),
                            "snapshot_date": self.snapshot_date,
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )
                output.flush()
                os.fsync(output.fileno())
                seen_numbers.add(number)

        temporary_shard = shard.with_suffix(shard.suffix + ".tmp")
        with partial.open("rb") as source, gzip.open(temporary_shard, "wb") as target:
            shutil.copyfileobj(source, target)
        os.replace(temporary_shard, shard)
        for temporary_path in (partial, issue_index, comment_index, comment_checkpoint):
            if temporary_path.exists():
                temporary_path.unlink()
        return shard, {
            "repository": full_name,
            "written": len(seen_numbers),
            "pagination": issue_pagination + comment_pagination,
            "resumed_partial_records": resumed_partial_records,
            "timeline_collection_status": "deferred_until_post_screen_enrichment",
            "collection_strategy": "repository_level_issue_and_comment_pagination",
        }

    def collect_repository(
        self,
        full_name: str,
        limit: int | None = None,
        comments_mode: str = "all",
    ) -> tuple[Path, dict[str, Any]]:
        if comments_mode not in {"all", "none"}:
            raise ValueError("comments_mode must be 'all' or 'none'")
        safe = full_name.replace("/", "__")
        out_dir = self.root / "data" / "raw" / "github" / safe
        out_dir.mkdir(parents=True, exist_ok=True)
        cap_suffix = f"cap{limit}" if limit is not None else "full"
        shard = out_dir / (
            f"issues_{self.date_from}_{self.date_to}_snapshot-{self.snapshot_date}_"
            f"{cap_suffix}_comments-{comments_mode}.jsonl.gz"
        )
        if shard.exists():
            try:
                with gzip.open(shard, "rt", encoding="utf-8") as handle:
                    count = sum(1 for line in handle if line.strip())
            except (EOFError, OSError) as exc:
                raise RuntimeError(
                    f"Incomplete immutable GitHub shard must be quarantined: {shard}"
                ) from exc
            return shard, {
                "repository": full_name,
                "written": count,
                "pagination": [],
                "reused_immutable_shard": True,
            }
        partial = shard.with_suffix(shard.suffix + ".partial.jsonl")
        seen_numbers: set[int] = set()
        if partial.exists():
            with partial.open("r", encoding="utf-8") as handle:
                for line in handle:
                    if line.strip():
                        seen_numbers.add(json.loads(line)["issue"]["number"])
        if limit is None:
            return self._collect_repository_bulk(
                full_name, shard, partial, seen_numbers, comments_mode
            )

        pagination: list[dict[str, Any]] = []
        written = len(seen_numbers)
        initial_seen = written
        with partial.open("a", encoding="utf-8") as handle:
            params = {
                "state": "all",
                "since": f"{self.date_from}T00:00:00Z",
                "sort": "created",
                "direction": "asc",
            }
            for page_no, (items, headers) in enumerate(
                self._pages(f"{API}/repos/{full_name}/issues", params), 1
            ):
                accepted = 0
                for issue in items:
                    created = issue["created_at"][:10]
                    if created > self.date_to:
                        continue
                    if created < self.date_from or "pull_request" in issue:
                        continue
                    number = issue["number"]
                    if number in seen_numbers:
                        continue
                    comments = (
                        self._all(issue["comments_url"])
                        if comments_mode == "all" and issue.get("comments", 0)
                        else []
                    )
                    timeline = self._all(
                        f"{API}/repos/{full_name}/issues/{number}/timeline"
                    )
                    handle.write(
                        json.dumps(
                            {
                                "issue": issue,
                                "comments": comments,
                                "timeline": timeline,
                                "collection_timestamp": datetime.now(timezone.utc).isoformat(),
                                "snapshot_date": self.snapshot_date,
                            },
                            ensure_ascii=False,
                        )
                        + "\n"
                    )
                    handle.flush()
                    os.fsync(handle.fileno())
                    seen_numbers.add(number)
                    written += 1
                    accepted += 1
                    if written >= limit:
                        break
                pagination.append(
                    {
                        "page": page_no,
                        "api_count": len(items),
                        "accepted": accepted,
                        "headers": headers,
                    }
                )
                if written >= limit or (
                    items and items[-1]["created_at"][:10] > self.date_to
                ):
                    break
        temporary_shard = shard.with_suffix(shard.suffix + ".tmp")
        with partial.open("rb") as source, gzip.open(temporary_shard, "wb") as target:
            shutil.copyfileobj(source, target)
        os.replace(temporary_shard, shard)
        partial.unlink()
        return shard, {
            "repository": full_name,
            "written": written,
            "pagination": pagination,
            "resumed_partial_records": initial_seen,
        }
