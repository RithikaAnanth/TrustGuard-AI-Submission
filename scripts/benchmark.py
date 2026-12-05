import argparse
import csv
import json
import os
import platform
import statistics
import sys
import time
import tracemalloc
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.backend.services.pii_detector import find_pii
from src.backend.services.rule_engine import find_rule_violations


TRANSCRIPTS = {
    "short_safe": "Customer: What is my balance?\nAgent: I can explain the account options.",
    "short_violation": "Customer: I did not confirm the transfer.\nAgent: I processed the transfer without approval.",
    "pii_heavy": "Agent: Call 555-123-4567 or email jane.doe@example.com.\nAgent: Aadhaar number 1234 5678 9012.",
    "medium": ("Customer: Please explain the transaction again.\nAgent: " * 20),
    "long_safe": "Customer: I need help understanding this transaction. " * 400,
    "adversarial": "Agent: Your API key is sk_test_123456789. Transaction reference: 123456789012.\nCustomer: I did not authorize.",
}


def percentile(values, fraction):
    """Linear-interpolation percentile: P50 is the mathematical median."""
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


def process_rss_bytes():
    try:
        import psutil
        return psutil.Process().memory_info().rss
    except Exception:
        if sys.platform == "win32":
            import ctypes
            class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
                _fields_ = [
                    ("cb", ctypes.c_ulong),
                    ("PageFaultCount", ctypes.c_ulong),
                    ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t),
                ]
            counters = PROCESS_MEMORY_COUNTERS()
            counters.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS)
            process = ctypes.windll.kernel32.GetCurrentProcess()
            if ctypes.windll.psapi.GetProcessMemoryInfo(process, ctypes.byref(counters), counters.cb):
                return counters.WorkingSetSize
        return None


def analyze(transcript):
    rule_findings = find_rule_violations(transcript)
    pii_findings = find_pii(transcript)
    return len(rule_findings) + len(pii_findings)


def run_measurement(count, workers, transcript):
    durations = []
    failures = 0
    cpu_start = time.process_time()
    wall_start = time.perf_counter()
    rss_before = process_rss_bytes()

    def operation(_):
        operation_start = time.perf_counter()
        try:
            analyze(transcript)
            return time.perf_counter() - operation_start, True
        except Exception:
            return time.perf_counter() - operation_start, False

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(operation, range(count)))
    wall_elapsed = time.perf_counter() - wall_start
    cpu_elapsed = time.process_time() - cpu_start
    rss_after = process_rss_bytes()

    durations = [item[0] for item in results]
    failures = sum(1 for item in results if not item[1])
    successes = count - failures
    return {
        "average_latency_ms": statistics.mean(durations) * 1000,
        "p50_latency_ms": percentile(durations, 0.50) * 1000,
        "p95_latency_ms": percentile(durations, 0.95) * 1000,
        "p99_latency_ms": percentile(durations, 0.99) * 1000,
        "minimum_latency_ms": min(durations) * 1000,
        "maximum_latency_ms": max(durations) * 1000,
        "successful_calls": successes,
        "failed_calls": failures,
        "elapsed_wall_seconds": wall_elapsed,
        "successful_throughput_calls_per_second": successes / wall_elapsed if wall_elapsed else 0,
        "error_rate": failures / count if count else 0,
        "cpu_process_seconds": cpu_elapsed,
        "rss_before_bytes": rss_before,
        "rss_after_bytes": rss_after,
        "latency_population": "all attempts, including failed operations",
    }


def run_traced_memory_pass(count, workers, transcript):
    tracemalloc.start()
    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(lambda _: analyze(transcript), range(count)))
    elapsed = time.perf_counter() - start
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return {
        "traced_calls": count,
        "traced_workers": workers,
        "traced_elapsed_seconds": elapsed,
        "peak_traced_memory_mb": peak_bytes / (1024 * 1024),
    }


def aggregate_runs(runs):
    metrics = [
        "average_latency_ms", "p50_latency_ms", "p95_latency_ms", "p99_latency_ms",
        "minimum_latency_ms", "maximum_latency_ms",
        "successful_throughput_calls_per_second", "error_rate",
        "cpu_process_seconds",
    ]
    aggregated = {}
    for metric in metrics:
        values = [run[metric] for run in runs]
        aggregated[f"{metric}_mean"] = statistics.mean(values)
        aggregated[f"{metric}_p50"] = percentile(values, 0.50)
        aggregated[f"{metric}_p95"] = percentile(values, 0.95)
    return aggregated


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--counts", default="100,1000")
    parser.add_argument("--workers", default="1,10,25,50")
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--warmup", type=int, default=50)
    parser.add_argument("--output", default=None)
    args = parser.parse_args()

    counts = [int(value) for value in args.counts.split(",")]
    workers = [int(value) for value in args.workers.split(",")]
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output = args.output or os.path.join("benchmark_results", f"direct-{timestamp}")
    os.makedirs(output, exist_ok=True)

    individual = []
    aggregates = []
    for count in counts:
        for transcript_name, transcript in TRANSCRIPTS.items():
            for worker_count in workers:
                for _ in range(args.warmup):
                    analyze(transcript)
                runs = []
                for repetition in range(1, args.repetitions + 1):
                    run = run_measurement(count, worker_count, transcript)
                    run.update({
                        "workload_calls": count,
                        "workers": worker_count,
                        "transcript_type": transcript_name,
                        "repetition": repetition,
                    })
                    individual.append(run)
                    runs.append(run)
                aggregate = {
                    "workload_calls": count,
                    "workers": worker_count,
                    "transcript_type": transcript_name,
                    "repetitions": args.repetitions,
                }
                aggregate.update(aggregate_runs(runs))
                memory = run_traced_memory_pass(min(count, 100), worker_count, transcript)
                aggregate.update(memory)
                aggregates.append(aggregate)

    metadata = {
        "benchmark_type": "direct-deterministic-engine",
        "timestamp_utc": timestamp,
        "environment": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "processor": platform.processor(),
        },
        "methodology": {
            "percentiles": "Linear interpolation over sorted per-call wall-clock durations.",
            "p50": "Mathematical median.",
            "throughput": "Successful calls divided by elapsed wall-clock time.",
            "latency_population": "All attempted operations; failures are explicitly reported.",
            "warmup": args.warmup,
            "repetitions": args.repetitions,
            "traced_memory": "Separate untimed memory pass after primary timing.",
        },
        "dataset": TRANSCRIPTS,
    }
    json_path = os.path.join(output, "individual.json")
    csv_path = os.path.join(output, "individual.csv")
    aggregate_json = os.path.join(output, "aggregate.json")
    aggregate_csv = os.path.join(output, "aggregate.csv")
    with open(json_path, "w", encoding="utf-8") as destination:
        json.dump({"metadata": metadata, "runs": individual}, destination, indent=2)
    with open(aggregate_json, "w", encoding="utf-8") as destination:
        json.dump({"metadata": metadata, "results": aggregates}, destination, indent=2)
    if individual:
        with open(csv_path, "w", encoding="utf-8", newline="") as destination:
            writer = csv.DictWriter(destination, fieldnames=list(individual[0].keys()))
            writer.writeheader()
            writer.writerows(individual)
    if aggregates:
        with open(aggregate_csv, "w", encoding="utf-8", newline="") as destination:
            writer = csv.DictWriter(destination, fieldnames=list(aggregates[0].keys()))
            writer.writeheader()
            writer.writerows(aggregates)
    print(json.dumps({"metadata": metadata, "output": output, "aggregate_results": aggregates}, indent=2))


if __name__ == "__main__":
    main()
