from __future__ import annotations

import gzip
import hashlib
import json
import os
import time
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import httpx
import yaml

API = "https://api.stackexchange.com/2.3"


def quarter_slices(start: date, end: date) -> list[tuple[date, date]]:
    slices: list[tuple[date, date]] = []
    cursor = start
    while cursor <= end:
        quarter_end_month = ((cursor.month - 1) // 3 + 1) * 3
        next_quarter = (
            date(cursor.year + 1, 1, 1)
            if quarter_end_month == 12
            else date(cursor.year, quarter_end_month + 1, 1)
        )
        slice_end = min(end, date.fromordinal(next_quarter.toordinal() - 1))
        slices.append((cursor, slice_end))
        cursor = date.fromordinal(slice_end.toordinal() + 1)
    return slices


def epoch_day(value: date, end_of_day: bool = False) -> int:
    moment = datetime(
        value.year,
        value.month,
        value.day,
        23 if end_of_day else 0,
        59 if end_of_day else 0,
        59 if end_of_day else 0,
        tzinfo=timezone.utc,
    )
    return int(moment.timestamp())


def canonical_response_hash(payload: dict[str, Any]) -> str:
    encoded = json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode()
    return hashlib.sha256(encoded).hexdigest()


def flatten_entities(config: dict[str, Any]) -> list[str]:
    return sorted(
        {
            str(term)
            for terms in config.get("text_entities", {}).values()
            for term in terms
        },
        key=str.casefold,
    )


def load_yaml(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def write_jsonl_gz(path: Path, rows: Iterable[dict[str, Any]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with gzip.open(temporary, "wt", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    os.replace(temporary, path)
    return path


@dataclass
class SearchHit:
    question: dict[str, Any]
    channels: set[str]
    queries: set[str]


class StackOverflowCollector:
    """Formal terms-v2 Stack Overflow collector with cached raw responses."""

    def __init__(
        self,
        root: Path,
        key: str | None,
        snapshot_date: str,
        max_pages_per_slice: int = 100,
        cache_only: bool = False,
    ) -> None:
        self.root = root
        self.key = key or None
        date.fromisoformat(snapshot_date)
        self.snapshot_date = snapshot_date
        self.max_pages_per_slice = max_pages_per_slice
        self.cache_only = cache_only
        self.client = httpx.Client(
            timeout=60,
            headers={"User-Agent": "llm-deployment-data-collection/1.0"},
        )
        self.response_dir = (
            root
            / "data"
            / "raw"
            / "stackoverflow"
            / f"snapshot-{snapshot_date}"
            / "query_responses"
        )
        self.response_dir.mkdir(parents=True, exist_ok=True)
        self.manifest_rows: list[dict[str, Any]] = []

    def close(self) -> None:
        self.client.close()

    @staticmethod
    def _safe_http_error(response: httpx.Response) -> RuntimeError:
        try:
            payload = response.json()
        except (ValueError, json.JSONDecodeError):
            payload = {}
        name = str(payload.get("error_name") or "http_error")
        message = str(payload.get("error_message") or "Stack Exchange request failed")
        return RuntimeError(
            f"Stack Exchange API HTTP {response.status_code}: {name}: {message}"
        )

    def _request(
        self,
        endpoint: str,
        public_params: dict[str, Any],
        *,
        query_id: str,
        channel: str,
        query_string: str,
        field: str,
        slice_from: str,
        slice_to: str,
        page: int,
    ) -> dict[str, Any]:
        cached = sorted(self.response_dir.glob(f"{query_id}_p{page:04d}_*.json.gz"))
        if cached:
            with gzip.open(cached[-1], "rt", encoding="utf-8") as handle:
                payload = json.load(handle)
            now = datetime.now(timezone.utc).isoformat()
            self._record_manifest(
                endpoint,
                public_params,
                query_id,
                channel,
                query_string,
                field,
                slice_from,
                slice_to,
                page,
                payload,
                now,
                now,
                cached[-1],
                True,
            )
            return payload
        if self.cache_only:
            raise RuntimeError(f"Cache-only run is missing {query_id} page {page}")

        params = {**public_params, "site": "stackoverflow", "pagesize": 100, "page": page}
        if self.key:
            params["key"] = self.key
        started = datetime.now(timezone.utc)
        response: httpx.Response | None = None
        for attempt in range(6):
            try:
                response = self.client.get(f"{API}/{endpoint}", params=params)
            except httpx.TransportError as exc:
                if attempt == 5:
                    raise RuntimeError(
                        "Stack Exchange API transport failure after retries"
                    ) from exc
                time.sleep(min(60, 2**attempt))
                continue
            if response.status_code < 400:
                break
            if response.status_code not in {429, 500, 502, 503, 504}:
                raise self._safe_http_error(response)
            time.sleep(min(60, 2**attempt))
        if response is None:
            raise RuntimeError("Stack Exchange API did not return a response")
        if response.status_code >= 400:
            raise self._safe_http_error(response)
        payload = response.json()
        ended = datetime.now(timezone.utc)
        response_hash = canonical_response_hash(payload)
        response_path = (
            self.response_dir
            / f"{query_id}_p{page:04d}_{response_hash[:16]}.json.gz"
        )
        if not response_path.exists():
            with gzip.open(response_path, "wt", encoding="utf-8") as handle:
                json.dump(payload, handle, ensure_ascii=False, sort_keys=True)
        self._record_manifest(
            endpoint,
            public_params,
            query_id,
            channel,
            query_string,
            field,
            slice_from,
            slice_to,
            page,
            payload,
            started.isoformat(),
            ended.isoformat(),
            response_path,
            False,
        )
        if payload.get("backoff"):
            time.sleep(int(payload["backoff"]))
        return payload

    def _record_manifest(
        self,
        endpoint: str,
        public_params: dict[str, Any],
        query_id: str,
        channel: str,
        query_string: str,
        field: str,
        slice_from: str,
        slice_to: str,
        page: int,
        payload: dict[str, Any],
        started: str,
        ended: str,
        response_path: Path,
        reused: bool,
    ) -> None:
        self.manifest_rows.append(
            {
                "query_id": query_id,
                "channel": channel,
                "endpoint": endpoint,
                "query_string": query_string,
                "field": field,
                "slice_from": slice_from,
                "slice_to": slice_to,
                "sort": public_params.get("sort", "creation"),
                "page": page,
                "returned_count": len(payload.get("items", [])),
                "execution_started_at": started,
                "execution_ended_at": ended,
                "response_sha256": canonical_response_hash(payload),
                "response_path": str(response_path.relative_to(self.root)),
                "has_more": bool(payload.get("has_more")),
                "quota_remaining": payload.get("quota_remaining"),
                "backoff": payload.get("backoff"),
                "reused_cached_response": reused,
            }
        )

    def _paged_query(
        self,
        endpoint: str,
        params: dict[str, Any],
        *,
        query_id: str,
        channel: str,
        query_string: str,
        field: str,
        slice_from: str,
        slice_to: str,
    ) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        page = 1
        while True:
            payload = self._request(
                endpoint,
                params,
                query_id=query_id,
                channel=channel,
                query_string=query_string,
                field=field,
                slice_from=slice_from,
                slice_to=slice_to,
                page=page,
            )
            items.extend(payload.get("items", []))
            if not payload.get("has_more"):
                break
            if page >= self.max_pages_per_slice:
                raise RuntimeError(
                    f"Query cap guard triggered: {query_id} still has_more at page {page}"
                )
            page += 1
        return items

    def collect_queries(
        self,
        text_entities: list[str],
        expanded_tags: list[str],
        slices: list[tuple[date, date]],
    ) -> dict[int, SearchHit]:
        hits: dict[int, SearchHit] = {}
        for term in text_entities:
            for field in ("title", "body"):
                for slice_start, slice_end in slices:
                    stable = f"text|{field}|{term}|{slice_start}|{slice_end}"
                    query_id = hashlib.sha256(stable.encode()).hexdigest()[:20]
                    params = {
                        field: term,
                        "fromdate": epoch_day(slice_start),
                        "todate": epoch_day(slice_end, end_of_day=True),
                        "order": "asc",
                        "sort": "creation",
                        "filter": "withbody",
                    }
                    rows = self._paged_query(
                        "search/advanced",
                        params,
                        query_id=query_id,
                        channel="text_entity",
                        query_string=term,
                        field=field,
                        slice_from=slice_start.isoformat(),
                        slice_to=slice_end.isoformat(),
                    )
                    for question in rows:
                        qid = int(question["question_id"])
                        hit = hits.setdefault(
                            qid,
                            SearchHit(question=question, channels=set(), queries=set()),
                        )
                        hit.channels.add("text_entity")
                        hit.queries.add(f"{field}:{term}")
        for tag in expanded_tags:
            for slice_start, slice_end in slices:
                stable = f"tag|{tag}|{slice_start}|{slice_end}"
                query_id = hashlib.sha256(stable.encode()).hexdigest()[:20]
                params = {
                    "tagged": tag,
                    "fromdate": epoch_day(slice_start),
                    "todate": epoch_day(slice_end, end_of_day=True),
                    "order": "asc",
                    "sort": "creation",
                    "filter": "withbody",
                }
                rows = self._paged_query(
                    "questions",
                    params,
                    query_id=query_id,
                    channel="expanded_tag",
                    query_string=tag,
                    field="tag",
                    slice_from=slice_start.isoformat(),
                    slice_to=slice_end.isoformat(),
                )
                for question in rows:
                    qid = int(question["question_id"])
                    hit = hits.setdefault(
                        qid,
                        SearchHit(question=question, channels=set(), queries=set()),
                    )
                    hit.channels.add("expanded_tag")
                    hit.queries.add(f"tag:{tag}")
        return hits

    def _fetch_evidence(
        self, questions: dict[int, dict[str, Any]]
    ) -> dict[int, dict[str, Any]]:
        enriched: dict[int, dict[str, Any]] = {}
        ids = sorted(questions)
        for start in range(0, len(ids), 50):
            chunk = ids[start : start + 50]
            id_string = ";".join(map(str, chunk))
            base_id = hashlib.sha256(f"evidence|{id_string}".encode()).hexdigest()[:20]
            answers = self._paged_query(
                f"questions/{id_string}/answers",
                {"filter": "withbody", "order": "asc", "sort": "creation"},
                query_id=f"{base_id}a",
                channel="evidence",
                query_string=id_string,
                field="answers",
                slice_from="",
                slice_to="",
            )
            question_comments = self._paged_query(
                f"questions/{id_string}/comments",
                {"filter": "withbody", "order": "asc", "sort": "creation"},
                query_id=f"{base_id}q",
                channel="evidence",
                query_string=id_string,
                field="question_comments",
                slice_from="",
                slice_to="",
            )
            answer_ids = [int(answer["answer_id"]) for answer in answers]
            answer_comments: list[dict[str, Any]] = []
            for answer_start in range(0, len(answer_ids), 100):
                answer_chunk = answer_ids[answer_start : answer_start + 100]
                answer_string = ";".join(map(str, answer_chunk))
                query_id = hashlib.sha256(
                    f"answer-comments|{answer_string}".encode()
                ).hexdigest()[:20]
                answer_comments.extend(
                    self._paged_query(
                        f"answers/{answer_string}/comments",
                        {"filter": "withbody", "order": "asc", "sort": "creation"},
                        query_id=query_id,
                        channel="evidence",
                        query_string=answer_string,
                        field="answer_comments",
                        slice_from="",
                        slice_to="",
                    )
                )
            for qid in chunk:
                answer_rows = [
                    answer
                    for answer in answers
                    if int(answer.get("question_id", -1)) == qid
                ]
                answer_id_set = {int(answer["answer_id"]) for answer in answer_rows}
                enriched[qid] = {
                    "question": questions[qid],
                    "answers": answer_rows,
                    "question_comments": [
                        comment
                        for comment in question_comments
                        if int(comment.get("post_id", -1)) == qid
                    ],
                    "answer_comments": [
                        comment
                        for comment in answer_comments
                        if int(comment.get("post_id", -1)) in answer_id_set
                    ],
                    "accepted_answer_id": questions[qid].get("accepted_answer_id"),
                    "collection_timestamp": datetime.now(timezone.utc).isoformat(),
                    "snapshot_date": self.snapshot_date,
                }
        return enriched

    def collect(
        self,
        config: dict[str, Any],
        expanded_tags: list[str],
        *,
        max_items: int | None = None,
    ) -> tuple[Path, dict[str, Any]]:
        date_from = date.fromisoformat(str(config["date_from"]))
        date_to = date.fromisoformat(str(config["date_to"]))
        cap_suffix = f"cap{max_items}" if max_items is not None else "full"
        output = (
            self.root
            / "data"
            / "raw"
            / "stackoverflow"
            / f"snapshot-{self.snapshot_date}"
            / f"questions_{date_from}_{date_to}_{cap_suffix}.jsonl.gz"
        )
        manifest_path = output.with_name(f"query_manifest_{cap_suffix}.jsonl")
        if output.exists():
            with gzip.open(output, "rt", encoding="utf-8") as handle:
                count = sum(1 for line in handle if line.strip())
            return output, {
                "written": count,
                "manifest": str(manifest_path.relative_to(self.root)),
                "reused_immutable_shard": True,
            }
        hits = self.collect_queries(
            flatten_entities(config),
            expanded_tags,
            quarter_slices(date_from, date_to),
        )
        selected_ids = sorted(hits)
        if max_items is not None:
            selected_ids = selected_ids[:max_items]
        questions = {qid: hits[qid].question for qid in selected_ids}
        enriched = self._fetch_evidence(questions)
        rows: list[dict[str, Any]] = []
        for qid in selected_ids:
            row = dict(enriched[qid])
            row["terms_v2_retrieval"] = {
                "channels": sorted(hits[qid].channels),
                "queries": sorted(hits[qid].queries),
            }
            rows.append(row)
        write_jsonl_gz(output, rows)
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = manifest_path.with_suffix(".jsonl.tmp")
        with temporary.open("w", encoding="utf-8", newline="\n") as handle:
            for row in self.manifest_rows:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        os.replace(temporary, manifest_path)
        return output, {
            "written": len(rows),
            "retrieved_unique": len(hits),
            "query_pages": len(self.manifest_rows),
            "manifest": str(manifest_path.relative_to(self.root)),
            "all_query_pages_terminated": all(
                not row["has_more"]
                for row in self.manifest_rows
                if row["page"]
                == max(
                    candidate["page"]
                    for candidate in self.manifest_rows
                    if candidate["query_id"] == row["query_id"]
                )
            ),
        }
