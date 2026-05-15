#!/usr/bin/env python3

import argparse
import concurrent.futures
import hashlib
import json
import queue
import random
import re
import signal
import sys
import threading
import time
from dataclasses import dataclass, asdict
from itertools import product
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple
from urllib.parse import urlencode, urljoin, urlparse

import requests
from requests.exceptions import RequestException


DEFAULT_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]
DEFAULT_IGNORE_CODES = {404}
DEFAULT_INTERESTING_CODES = {
    200,
    201,
    202,
    204,
    301,
    302,
    307,
    308,
    400,
    401,
    403,
    405,
    409,
    415,
    422,
    429,
    500,
}
DEFAULT_TIMEOUT = 8.0

PRINT_LOCK = threading.Lock()
STOP_EVENT = threading.Event()


@dataclass
class Finding:
    method: str
    url: str
    path: str
    status: Optional[int]
    length: int
    words: int
    lines: int
    elapsed_ms: int
    content_type: str
    title: str
    body_hash: str
    location: str
    server: str
    interesting_reason: str
    sample: str


class GracefulKiller:
    def __init__(self) -> None:
        signal.signal(signal.SIGINT, self.exit_gracefully)
        signal.signal(signal.SIGTERM, self.exit_gracefully)

    def exit_gracefully(self, signum, frame) -> None:
        STOP_EVENT.set()
        safe_print("\n[!] Stop requested. Waiting for active workers to finish...")


def safe_print(message: str) -> None:
    with PRINT_LOCK:
        print(message, flush=True)


def read_lines(path: Optional[str]) -> List[str]:
    if not path:
        return []

    values: List[str] = []
    with open(path, "r", encoding="utf-8", errors="ignore") as handle:
        for raw in handle:
            line = raw.strip()
            if not line:
                continue
            if line.startswith("#"):
                continue
            values.append(line.strip("/"))

    return dedupe_keep_order(values)


def dedupe_keep_order(values: Iterable[str]) -> List[str]:
    seen: Set[str] = set()
    out: List[str] = []

    for value in values:
        if value not in seen:
            seen.add(value)
            out.append(value)

    return out


def parse_header(header_values: Sequence[str]) -> Dict[str, str]:
    headers: Dict[str, str] = {}

    for header in header_values:
        if ":" not in header:
            raise ValueError(f"Invalid header format: {header!r}. Use 'Name: value'.")

        name, value = header.split(":", 1)
        headers[name.strip()] = value.strip()

    return headers


def parse_query(query: Optional[str]) -> Dict[str, str]:
    if not query:
        return {}

    if query.startswith("?"):
        query = query[1:]

    params: Dict[str, str] = {}

    for pair in query.split("&"):
        if not pair:
            continue

        if "=" in pair:
            key, value = pair.split("=", 1)
        else:
            key, value = pair, ""

        params[key] = value

    return params


def load_json_value(raw: Optional[str], file_path: Optional[str]) -> Optional[object]:
    if raw and file_path:
        raise ValueError("Use either --json or --json-file, not both.")

    if file_path:
        return json.loads(Path(file_path).read_text(encoding="utf-8"))

    if raw:
        return json.loads(raw)

    return None


def normalize_base_url(url: str) -> str:
    parsed = urlparse(url)

    if not parsed.scheme:
        url = "http://" + url

    return url.rstrip("/") + "/"


def build_path_parts(
    base_words: List[str],
    action_words: List[str],
    depth: int,
    include_base_only: bool,
    include_actions_only: bool,
) -> List[str]:
    paths: List[str] = []

    clean_base = [word.strip("/") for word in base_words if word.strip("/")]
    clean_actions = [word.strip("/") for word in action_words if word.strip("/")]

    if include_base_only:
        paths.extend(clean_base)

    if include_actions_only:
        paths.extend(clean_actions)

    if depth <= 0:
        return dedupe_keep_order(paths)

    if not clean_base:
        clean_base = [""]

    if not clean_actions:
        clean_actions = [""]

    for base in clean_base:
        for current_depth in range(1, depth + 1):
            for combo in product(clean_actions, repeat=current_depth):
                parts = [part for part in [base, *combo] if part]
                if parts:
                    paths.append("/".join(parts))

    return dedupe_keep_order(paths)


def build_url(base_url: str, path: str, query_params: Dict[str, str]) -> str:
    url = urljoin(base_url, path.lstrip("/"))

    if query_params:
        separator = "&" if "?" in url else "?"
        url = url + separator + urlencode(query_params)

    return url


def body_signature(body: bytes) -> Tuple[int, int, int, str, str]:
    text = body.decode("utf-8", errors="replace")
    length = len(body)
    words = len(re.findall(r"\S+", text))
    lines = text.count("\n") + 1 if text else 0
    body_hash = hashlib.sha256(body).hexdigest()[:16]
    sample = collapse_text(text[:300])

    return length, words, lines, body_hash, sample


def collapse_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def extract_title(body: bytes, content_type: str) -> str:
    if "html" not in content_type.lower():
        return ""

    text = body.decode("utf-8", errors="ignore")
    match = re.search(r"<title[^>]*>(.*?)</title>", text, re.IGNORECASE | re.DOTALL)

    if not match:
        return ""

    return collapse_text(match.group(1))[:120]


def classify_reason(
    status: Optional[int],
    length: int,
    baseline: Dict[Tuple[str, int], Tuple[int, str]],
    method: str,
    path_depth: int,
    body_hash: str,
    ignore_codes: Set[int],
    interesting_codes: Set[int],
    include_all: bool,
) -> Optional[str]:
    if status is None:
        return "request-error"

    if include_all:
        return "include-all"

    if status in ignore_codes:
        return None

    if status in interesting_codes:
        return f"interesting-status-{status}"

    key = (method, path_depth)
    baseline_value = baseline.get(key)

    if baseline_value:
        baseline_length, baseline_hash = baseline_value
        if body_hash != baseline_hash:
            return "body-differs-from-baseline"
        if abs(length - baseline_length) > 20:
            return "length-differs-from-baseline"

    if status >= 500:
        return "server-error"

    if status in {400, 401, 403, 405, 409, 415, 422}:
        return f"api-like-status-{status}"

    return None


def make_baselines(
    session: requests.Session,
    base_url: str,
    methods: List[str],
    max_depth: int,
    headers: Dict[str, str],
    query_params: Dict[str, str],
    json_body: Optional[object],
    timeout: float,
    verify_tls: bool,
    proxies: Optional[Dict[str, str]],
) -> Dict[Tuple[str, int], Tuple[int, str]]:
    baseline: Dict[Tuple[str, int], Tuple[int, str]] = {}

    for method in methods:
        for depth in range(1, max_depth + 2):
            random_parts = [
                f"__definitely_not_real_{random.randint(100000, 999999)}__"
                for _ in range(depth)
            ]
            path = "/".join(random_parts)
            url = build_url(base_url, path, query_params)

            try:
                response = session.request(
                    method=method,
                    url=url,
                    headers=headers,
                    json=json_body if method not in {"GET", "HEAD", "OPTIONS"} else None,
                    timeout=timeout,
                    verify=verify_tls,
                    allow_redirects=False,
                    proxies=proxies,
                )
                length, _, _, body_hash, _ = body_signature(response.content)
                baseline[(method, depth - 1)] = (length, body_hash)
            except RequestException:
                continue

    return baseline


def fuzz_one(
    session: requests.Session,
    method: str,
    base_url: str,
    path: str,
    headers: Dict[str, str],
    query_params: Dict[str, str],
    json_body: Optional[object],
    timeout: float,
    verify_tls: bool,
    proxies: Optional[Dict[str, str]],
    baseline: Dict[Tuple[str, int], Tuple[int, str]],
    ignore_codes: Set[int],
    interesting_codes: Set[int],
    include_all: bool,
) -> Optional[Finding]:
    if STOP_EVENT.is_set():
        return None

    url = build_url(base_url, path, query_params)
    path_depth = len([part for part in path.split("/") if part]) - 1

    try:
        start = time.perf_counter()
        response = session.request(
            method=method,
            url=url,
            headers=headers,
            json=json_body if method not in {"GET", "HEAD", "OPTIONS"} else None,
            timeout=timeout,
            verify=verify_tls,
            allow_redirects=False,
            proxies=proxies,
        )
        elapsed_ms = int((time.perf_counter() - start) * 1000)

        content_type = response.headers.get("Content-Type", "")
        location = response.headers.get("Location", "")
        server = response.headers.get("Server", "")
        length, words, lines, body_hash, sample = body_signature(response.content)
        title = extract_title(response.content, content_type)

        reason = classify_reason(
            status=response.status_code,
            length=length,
            baseline=baseline,
            method=method,
            path_depth=path_depth,
            body_hash=body_hash,
            ignore_codes=ignore_codes,
            interesting_codes=interesting_codes,
            include_all=include_all,
        )

        if not reason:
            return None

        return Finding(
            method=method,
            url=url,
            path="/" + path.strip("/"),
            status=response.status_code,
            length=length,
            words=words,
            lines=lines,
            elapsed_ms=elapsed_ms,
            content_type=content_type,
            title=title,
            body_hash=body_hash,
            location=location,
            server=server,
            interesting_reason=reason,
            sample=sample,
        )

    except RequestException as exc:
        if include_all:
            return Finding(
                method=method,
                url=url,
                path="/" + path.strip("/"),
                status=None,
                length=0,
                words=0,
                lines=0,
                elapsed_ms=0,
                content_type="",
                title="",
                body_hash="",
                location="",
                server="",
                interesting_reason="request-error",
                sample=str(exc)[:300],
            )

    return None


def writer_thread(output_file: Optional[str], result_queue: "queue.Queue[Optional[Finding]]") -> None:
    handle = None

    try:
        if output_file:
            handle = open(output_file, "a", encoding="utf-8")

        while True:
            finding = result_queue.get()

            if finding is None:
                break

            if handle:
                handle.write(json.dumps(asdict(finding), ensure_ascii=False) + "\n")
                handle.flush()

    finally:
        if handle:
            handle.close()


def format_finding(finding: Finding) -> str:
    status = str(finding.status) if finding.status is not None else "ERR"

    extra: List[str] = []

    if finding.content_type:
        extra.append(f"ct={finding.content_type.split(';')[0]}")

    if finding.location:
        extra.append(f"loc={finding.location[:80]}")

    if finding.title:
        extra.append(f"title={finding.title!r}")

    if finding.server:
        extra.append(f"server={finding.server!r}")

    if finding.sample:
        extra.append(f"sample={finding.sample[:120]!r}")

    suffix = " ".join(extra)

    return (
        f"[{finding.interesting_reason}] "
        f"{finding.method:<7} {status:<3} "
        f"len={finding.length:<6} "
        f"words={finding.words:<5} "
        f"time={finding.elapsed_ms:<5}ms "
        f"{finding.path} "
        f"{suffix}"
    )


def parse_csv_ints(value: str) -> Set[int]:
    if not value:
        return set()

    out: Set[int] = set()

    for part in value.split(","):
        part = part.strip()
        if not part:
            continue
        out.add(int(part))

    return out


def parse_csv_strings(value: str) -> List[str]:
    if not value:
        return []

    return [part.strip().upper() for part in value.split(",") if part.strip()]


def main() -> int:
    GracefulKiller()

    parser = argparse.ArgumentParser(
        description="Fuzz API endpoints across multiple HTTP methods and multi-level paths."
    )

    parser.add_argument(
        "-u",
        "--url",
        required=True,
        help="Base URL, for example http://apigateway:8000/",
    )
    parser.add_argument(
        "-b",
        "--base-wordlist",
        help="Wordlist for base endpoints, for example users/files/render.",
    )
    parser.add_argument(
        "-a",
        "--action-wordlist",
        help="Wordlist for actions or nested path components.",
    )
    parser.add_argument(
        "--base",
        action="append",
        default=[],
        help="Add a single base endpoint. Can be repeated.",
    )
    parser.add_argument(
        "--action",
        action="append",
        default=[],
        help="Add a single action/path component. Can be repeated.",
    )
    parser.add_argument(
        "-d",
        "--depth",
        type=int,
        default=2,
        help="Maximum action nesting depth after the base endpoint. Default: 2.",
    )
    parser.add_argument(
        "-X",
        "--methods",
        default=",".join(DEFAULT_METHODS),
        help=f"Comma-separated HTTP methods. Default: {','.join(DEFAULT_METHODS)}.",
    )
    parser.add_argument(
        "-H",
        "--header",
        action="append",
        default=[],
        help="HTTP header. Example: -H 'Authorization: Bearer token'. Can be repeated.",
    )
    parser.add_argument(
        "-q",
        "--query",
        help="Query string to append. Example: 'apikey=abc&debug=true'.",
    )
    parser.add_argument(
        "--json",
        help="Raw JSON request body for non-GET methods.",
    )
    parser.add_argument(
        "--json-file",
        help="Path to JSON request body file for non-GET methods.",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT,
        help=f"Request timeout in seconds. Default: {DEFAULT_TIMEOUT}.",
    )
    parser.add_argument(
        "-t",
        "--threads",
        type=int,
        default=20,
        help="Number of concurrent workers. Default: 20.",
    )
    parser.add_argument(
        "--proxy",
        help="Proxy URL, for example http://127.0.0.1:8080.",
    )
    parser.add_argument(
        "-k",
        "--insecure",
        action="store_true",
        help="Disable TLS certificate verification.",
    )
    parser.add_argument(
        "--ignore-codes",
        default=",".join(str(code) for code in sorted(DEFAULT_IGNORE_CODES)),
        help="Comma-separated status codes to suppress. Default: 404.",
    )
    parser.add_argument(
        "--interesting-codes",
        default=",".join(str(code) for code in sorted(DEFAULT_INTERESTING_CODES)),
        help="Comma-separated status codes to always print.",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Print all responses, including ignored status codes.",
    )
    parser.add_argument(
        "--no-baseline",
        action="store_true",
        help="Disable baseline random-path comparison.",
    )
    parser.add_argument(
        "--include-base-only",
        action="store_true",
        default=True,
        help="Include base endpoints without actions. Default: enabled.",
    )
    parser.add_argument(
        "--include-actions-only",
        action="store_true",
        help="Also test action words directly at root.",
    )
    parser.add_argument(
        "-o",
        "--output",
        help="Write findings as JSONL to this file.",
    )

    args = parser.parse_args()

    try:
        base_url = normalize_base_url(args.url)
        methods = parse_csv_strings(args.methods)
        headers = parse_header(args.header)
        query_params = parse_query(args.query)
        json_body = load_json_value(args.json, args.json_file)
        ignore_codes = parse_csv_ints(args.ignore_codes)
        interesting_codes = parse_csv_ints(args.interesting_codes)
    except Exception as exc:
        safe_print(f"[!] Argument error: {exc}")
        return 2

    base_words = dedupe_keep_order(read_lines(args.base_wordlist) + [word.strip("/") for word in args.base])
    action_words = dedupe_keep_order(read_lines(args.action_wordlist) + [word.strip("/") for word in args.action])

    if not base_words and not action_words:
        safe_print("[!] Provide at least one base/action wordlist or --base/--action value.")
        return 2

    paths = build_path_parts(
        base_words=base_words,
        action_words=action_words,
        depth=args.depth,
        include_base_only=args.include_base_only,
        include_actions_only=args.include_actions_only,
    )

    if not paths:
        safe_print("[!] No paths generated.")
        return 2

    proxies = {"http": args.proxy, "https": args.proxy} if args.proxy else None
    verify_tls = not args.insecure

    session = requests.Session()

    result_queue: "queue.Queue[Optional[Finding]]" = queue.Queue()
    writer = threading.Thread(target=writer_thread, args=(args.output, result_queue), daemon=True)
    writer.start()

    safe_print(f"[*] Target: {base_url}")
    safe_print(f"[*] Methods: {', '.join(methods)}")
    safe_print(f"[*] Paths generated: {len(paths)}")
    safe_print(f"[*] Requests planned: {len(paths) * len(methods)}")
    safe_print(f"[*] Threads: {args.threads}")

    baseline: Dict[Tuple[str, int], Tuple[int, str]] = {}

    if not args.no_baseline:
        safe_print("[*] Building random-path baselines...")
        baseline = make_baselines(
            session=session,
            base_url=base_url,
            methods=methods,
            max_depth=args.depth,
            headers=headers,
            query_params=query_params,
            json_body=json_body,
            timeout=args.timeout,
            verify_tls=verify_tls,
            proxies=proxies,
        )
        safe_print(f"[*] Baselines collected: {len(baseline)}")

    total = len(paths) * len(methods)
    completed = 0
    findings = 0

    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.threads) as executor:
            future_map = {}

            for path in paths:
                for method in methods:
                    if STOP_EVENT.is_set():
                        break

                    future = executor.submit(
                        fuzz_one,
                        session,
                        method,
                        base_url,
                        path,
                        headers,
                        query_params,
                        json_body,
                        args.timeout,
                        verify_tls,
                        proxies,
                        baseline,
                        ignore_codes,
                        interesting_codes,
                        args.all,
                    )
                    future_map[future] = (method, path)

                if STOP_EVENT.is_set():
                    break

            for future in concurrent.futures.as_completed(future_map):
                completed += 1

                if completed % 250 == 0:
                    safe_print(f"[*] Progress: {completed}/{total}")

                try:
                    finding = future.result()
                except Exception as exc:
                    method, path = future_map[future]
                    safe_print(f"[!] Worker error for {method} /{path}: {exc}")
                    continue

                if finding:
                    findings += 1
                    safe_print(format_finding(finding))
                    result_queue.put(finding)

                if STOP_EVENT.is_set():
                    break

    finally:
        result_queue.put(None)
        writer.join(timeout=3)

    safe_print(f"[*] Complete. Requests finished: {completed}. Findings: {findings}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())