import argparse
import csv
import json
import os
import platform
import statistics
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


TRANSCRIPTS = {
    "short_safe": "Customer: What is my balance?\nAgent: I can explain the account options.",
    "short_violation": "Customer: I did not confirm the transfer.\nAgent: I processed the transfer without approval.",
    "pii_heavy": "Agent: Call 555-123-4567 or email jane.doe@example.com.",
    "medium": "Customer: Explain this transaction.\nAgent: " + ("I can help with the account process. " * 20),
    "long_safe": "Customer: " + ("I need help understanding this transaction. " * 400),
}


def percentile(values, fraction):
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * fraction
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    weight = position - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def request_json(method, url, payload=None, timeout=30):
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = Request(url, data=data, headers=headers, method=method)
    with urlopen(request, timeout=timeout) as response:
        return response.status, json.loads(response.read().decode("utf-8"))


def run_api_workload(base_url, count, workers, transcript, prefix):
    durations = []
    failures = 0
    successful_creations = 0
    wall_start = time.perf_counter()
    cpu_start = time.process_time()

    def operation(index):
        call_id = f"{prefix}-{index}"
        payload = {
            "call_id": call_id,
            "agent_id": f"{prefix}-AGENT",
            "transcript": transcript,
        }
        started = time.perf_counter()
        try:
            status, response = request_json("POST", f"{base_url}/api/calls", payload)
            elapsed = time.perf_counter() - started
            created = bool(response.get("created"))
            return elapsed, status, created, index
        except (HTTPError, URLError, TimeoutError, json.JSONDecodeError):
            return time.perf_counter() - started, 0, False, index

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(operation, range(count)))

    elapsed_wall = time.perf_counter() - wall_start
    cpu_elapsed = time.process_time() - cpu_start
    durations = [item[0] for item in results]
    failures = sum(1 for item in results if item[1] == 0 or item[2] is False)
    successful_creations = sum(1 for item in results if item[1] == 201 and item[2])

    persisted = 0
    for item in results:
        if item[1] == 201 and item[2]:
            call_id = f"{prefix}-{item[3]}"
            try:
                _, detail = request_json("GET", f"{base_url}/api/calls/{call_id}")
                if detail.get("call_id") == call_id:
                    persisted += 1
            except (HTTPError, URLError, TimeoutError, json.JSONDecodeError):
                pass

    return {
        "workload_calls": count,
        "workers": workers,
        "average_latency_ms": statistics.mean(durations) * 1000,
        "p50_latency_ms": percentile(durations, 0.50) * 1000,
        "p95_latency_ms": percentile(durations, 0.95) * 1000,
        "p99_latency_ms": percentile(durations, 0.99) * 1000,
        "minimum_latency_ms": min(durations) * 1000,
        "maximum_latency_ms": max(durations) * 1000,
        "elapsed_wall_seconds": elapsed_wall,
        "successful_calls": successful_creations,
        "failed_calls": failures,
        "successful_throughput_calls_per_second": successful_creations / elapsed_wall if elapsed_wall else 0,
        "error_rate": failures / count if count else 0,
        "persisted_calls": persisted,
        "cpu_process_seconds": cpu_elapsed,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--counts", default="100,1000")
    parser.add_argument("--workers", default="1,10,25,50")
    parser.add_argument("--repetitions", type=int, default=1)
    parser.add_argument("--warmup", type=int, default=10)
    parser.add_argument("--output", default=None)
    args = parser.parse_args()

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_prefix = f"BENCH-{timestamp}-{uuid.uuid4().hex[:8]}"
    output = args.output or os.path.join("benchmark_results", f"api-{timestamp}")
    os.makedirs(output, exist_ok=True)

    for _ in range(args.warmup):
        request_json("POST", f"{args.base_url}/api/calls", {
            "call_id": f"{run_prefix}-warmup-{uuid.uuid4().hex}",
            "agent_id": f"{run_prefix}-AGENT",
            "transcript": TRANSCRIPTS["short_safe"],
        })

    rows = []
    for count in [int(value) for value in args.counts.split(",")]:
        for transcript_name, transcript in TRANSCRIPTS.items():
            for worker_count in [int(value) for value in args.workers.split(",")]:
                repetitions = []
                for repetition in range(1, args.repetitions + 1):
                    prefix = f"{run_prefix}-{count}-{worker_count}-{transcript_name}-{repetition}"
                    row = run_api_workload(args.base_url, count, worker_count, transcript, prefix)
                    row.update({
                        "workload_calls": count,
                        "workers": worker_count,
                        "transcript_type": transcript_name,
                        "repetition": repetition,
                    })
                    rows.append(row)
                    repetitions.append(row)

    metadata = {
        "benchmark_type": "full-http-api-postgresql",
        "timestamp_utc": timestamp,
        "base_url": args.base_url,
        "environment": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "processor": platform.processor(),
        },
        "methodology": {
            "percentiles": "Linear interpolation over sorted HTTP request durations.",
            "p50": "Mathematical median.",
            "throughput": "Successful persisted call creations divided by elapsed wall-clock time.",
            "failures": "Non-201 responses, exceptions and duplicate creations are separated.",
            "latency_population": "All HTTP POST attempt durations.",
            "warmup_calls": args.warmup,
            "repetitions": args.repetitions,
        },
        "dataset": TRANSCRIPTS,
        "isolated_prefix": run_prefix,
    }
    json_path = os.path.join(output, "results.json")
    csv_path = os.path.join(output, "results.csv")
    with open(json_path, "w", encoding="utf-8") as destination:
        json.dump({"metadata": metadata, "results": rows}, destination, indent=2)
    if rows:
        with open(csv_path, "w", encoding="utf-8", newline="") as destination:
            writer = csv.DictWriter(destination, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
    print(json.dumps({"metadata": metadata, "results": rows}, indent=2))


if __name__ == "__main__":
    main()
