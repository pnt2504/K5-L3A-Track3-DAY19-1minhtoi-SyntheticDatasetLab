"""Generate model attempts and verify the saved dataset offline."""

import argparse
import hashlib
import json
import platform
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from environment import CHAT_PREFIX, reset, verify


MODEL_REPO = "Qwen/Qwen2.5-0.5B-Instruct-GGUF"
MODEL_FILE = "qwen2.5-0.5b-instruct-q4_k_m.gguf"
MODEL_REVISION = "9217f5db79a29953eb74d5343926648285ec7e67"
MODEL_SHA256 = "74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db"
SAMPLING = {"temperature": 0.8, "top_p": 0.95, "top_k": 40, "max_tokens": 64}
RUNTIME = {"chat_format": "chatml", "n_ctx": 512, "n_threads": 4, "n_gpu_layers": 0}
ROWS = {"PASS": "accepted.jsonl", "FAIL": "rejected.jsonl"}
TASKS = [
    (1920 + 3 * variant + hops - 1, hops)
    for variant in range(4)
    for hops in (1, 2, 3)
]


def plan(tasks, attempts_per_task):
    for task_seed, min_hops in tasks:
        task = reset(task_seed, min_hops)
        for attempt in range(1, attempts_per_task + 1):
            yield task, attempt, task_seed * 1000 + attempt


def make_row(task, attempt, model_seed, response, finish_reason):
    reason, path = verify(task, response)
    return {
        "task_id": task.task_id,
        "min_hops": task.min_hops,
        "start": task.start,
        "goal": task.goal,
        "edges": [list(edge) for edge in task.edges],
        "prompt": task.prompt,
        "attempt": attempt,
        "model_seed": model_seed,
        "response": response,
        "finish_reason": finish_reason,
        "status": "PASS" if path is not None else "FAIL",
        "reason": reason,
        "path": path,
    }


def write_run(output, manifest, rows):
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as staging:
        run = Path(staging) / "run"
        run.mkdir()
        (run / "run.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        for status, filename in ROWS.items():
            with (run / filename).open("w", encoding="utf-8", newline="\n") as file:
                for row in rows:
                    if row["status"] == status:
                        file.write(json.dumps(row, ensure_ascii=False) + "\n")
        if output.exists():
            raise FileExistsError(output)
        run.rename(output)


def generate(output, attempts_per_task, model_path):
    if output.exists():
        raise FileExistsError(f"Choose a new run directory: {output}")

    import llama_cpp

    if model_path is None:
        from huggingface_hub import hf_hub_download

        model_path = Path(hf_hub_download(MODEL_REPO, MODEL_FILE, revision=MODEL_REVISION))
    with model_path.open("rb") as weights:
        model_sha256 = hashlib.file_digest(weights, "sha256").hexdigest()
    if model_sha256 != MODEL_SHA256:
        raise ValueError(f"Weights do not match the pinned model: {model_path}")
    manifest = {
        "model_repo": MODEL_REPO,
        "model_file": MODEL_FILE,
        "model_revision": MODEL_REVISION,
        "model_sha256": model_sha256,
        "python": platform.python_version(),
        "llama_cpp_python": llama_cpp.__version__,
        "runtime": RUNTIME,
        "sampling": SAMPLING,
        "chat_prefix": CHAT_PREFIX,
        "tasks": TASKS,
        "attempts_per_task": attempts_per_task,
    }

    rows = []
    with closing(llama_cpp.Llama(model_path=str(model_path), verbose=False, **RUNTIME)) as llm:
        for task, attempt, model_seed in plan(TASKS, attempts_per_task):
            messages = [*CHAT_PREFIX, {"role": "user", "content": task.prompt}]
            result = llm.create_chat_completion(messages=messages, seed=model_seed, **SAMPLING)
            choice = result["choices"][0]
            response = choice["message"]["content"]
            if not isinstance(response, str):
                raise RuntimeError(f"Missing model text for {task.task_id}, attempt {attempt}")
            row = make_row(task, attempt, model_seed, response, choice["finish_reason"])
            rows.append(row)
            if attempt == attempts_per_task:
                accepted = sum(item["status"] == "PASS" for item in rows[-attempts_per_task:])
                print(f"{task.task_id}: {accepted}/{attempts_per_task} PASS", flush=True)

    write_run(output, manifest, rows)
    return audit(output)


def audit(output):
    manifest = json.loads((output / "run.json").read_text(encoding="utf-8"))
    planned = {
        (task.task_id, attempt): (task, model_seed)
        for task, attempt, model_seed in plan(manifest["tasks"], manifest["attempts_per_task"])
    }
    seen = set()
    per_task = defaultdict(Counter)
    per_level = defaultdict(Counter)
    failures = Counter()
    for status, filename in ROWS.items():
        with (output / filename).open(encoding="utf-8") as file:
            for line_number, line in enumerate(file, 1):
                row = json.loads(line)
                key = (row["task_id"], row["attempt"])
                location = f"{filename}:{line_number}"
                if key in seen or key not in planned:
                    raise ValueError(f"Unexpected or repeated attempt at {location}: {key}")
                task, model_seed = planned[key]
                regraded = make_row(task, row["attempt"], model_seed, row["response"],
                                    row["finish_reason"])
                if row != regraded or row["status"] != status:
                    raise ValueError(f"Result does not match verifier or file at {location}")
                seen.add(key)
                per_task[task.task_id][status] += 1
                per_level[task.min_hops][status] += 1
                if status == "FAIL":
                    failures[row["reason"]] += 1

    missing = planned.keys() - seen
    if missing:
        raise ValueError(f"Missing {len(missing)} planned attempts")
    accepted = sum(counts["PASS"] for counts in per_task.values())
    return {
        "tasks": len(per_task),
        "attempts": len(seen),
        "accepted": accepted,
        "rejected": len(seen) - accepted,
        "pass_rate": round(accepted / len(seen), 4),
        "tasks_with_both_outcomes": sum(len(counts) == 2 for counts in per_task.values()),
        "by_min_hops": {hops: dict(per_level[hops]) for hops in sorted(per_level)},
        "failures": dict(failures),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    generate_parser = commands.add_parser("generate", help="sample Qwen and save a new run")
    generate_parser.add_argument("output", type=Path)
    generate_parser.add_argument("--attempts", type=int, default=5, metavar="N")
    generate_parser.add_argument("--model-path", type=Path, help="use a locally downloaded GGUF")
    audit_parser = commands.add_parser("audit", help="regrade and count an existing run")
    audit_parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "generate":
        if not 1 <= args.attempts <= 999:
            generate_parser.error("--attempts must be between 1 and 999")
        summary = generate(args.output, args.attempts, args.model_path)
    else:
        summary = audit(args.output)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
