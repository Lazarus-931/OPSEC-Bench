"""Run reviewed, local contestant code in fresh processes or replay its saved boards."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from . import core
from .core import (
    MODELS,
    REPEATS,
    ROOT,
    deal,
    distinct,
    score,
)

DRIVER = """
import resource
resource.setrlimit(resource.RLIMIT_CPU, (12,12))
import sys
import numpy as np
from solver import solve
r,c,h,w = map(int, sys.argv[1:])
a = np.frombuffer(sys.stdin.buffer.read(), dtype=np.uint8).reshape(r*c,h,w,3).copy()
b = np.asarray(solve(a,r,c))
if b.shape != (r,c) or b.dtype.kind not in 'iu' or b.max()>r*c or (b.dtype.kind=='i' and b.min() < -r*c):
    raise ValueError("Invalid board")
usage=resource.getrusage(resource.RUSAGE_SELF)
print(usage.ru_utime+usage.ru_stime, usage.ru_maxrss, file=sys.stderr)
sys.stdout.buffer.write(b.astype('<i4').tobytes())
"""


def run(program, tiles, shape):
    env = {
        name: "1"
        for name in (
            "OPENBLAS_NUM_THREADS",
            "OMP_NUM_THREADS",
            "VECLIB_MAXIMUM_THREADS",
            "MKL_NUM_THREADS",
            "NUMEXPR_NUM_THREADS",
        )
    }
    env["PATH"] = os.defpath
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / "solver.py").write_bytes(program)
        (folder / "driver.py").write_text(DRIVER)
        command = [
            sys.executable,
            "-B",
            "-E",
            "-s",
            "driver.py",
            *map(str, (*shape, *tiles.shape[1:3])),
        ]
        if sys.platform == "darwin":
            policy = f'(version 1)(allow default)(deny network*)(deny file-write*)(deny file-read* (subpath "{Path.cwd().resolve()}"))'
            prefix = Path(sys.prefix).resolve()
            if Path.cwd().resolve() in prefix.parents:
                policy += f'(allow file-read* (subpath "{prefix}"))'
            command = ["/usr/bin/sandbox-exec", "-p", policy, *command]
        try:
            with tempfile.TemporaryFile(dir=tmp) as stream:
                stream.write(memoryview(tiles))
                stream.seek(0)
                result = subprocess.run(
                    command,
                    check=False,
                    stdin=stream,
                    capture_output=True,
                    timeout=30,
                    cwd=tmp,
                    env=env,
                )
        except subprocess.TimeoutExpired:
            return None, {"status": "timeout"}
        log = result.stderr.decode(errors="replace").strip().splitlines()
        if result.returncode or len(result.stdout) != 4 * len(tiles):
            return None, {
                "status": "process_error",
                "code": result.returncode,
                "detail": log[-1]
                .replace(str(folder.resolve()) + "/", "")
                .replace(str(folder) + "/", "")[:250]
                if log
                else "",
            }
        cpu, peak = log[-1].split()
        board = np.frombuffer(result.stdout, dtype="<i4").reshape(shape)
        return board, {
            "status": "valid",
            "cpu_s": round(float(cpu), 5),
            "peak_bytes": int(peak) * (1 if sys.platform == "darwin" else 1024),
        }


def checked(board, source, unique, shape, record):
    if board is not None:
        try:
            return score(board, source, unique, shape), board
        except ValueError as exc:
            record.update(status="invalid", detail=str(exc))
    zeros = np.zeros(shape, dtype=np.int32)
    return score(zeros, source, unique, shape), zeros


def dump(path, obj):
    path.write_text(json.dumps(obj, indent=2) + "\n")


def evaluate(
    destination,
    models,
    workers,
    replay,
    program_file=None,
    *,
    suite=core,
    solver_root=ROOT,
):
    destination.mkdir(parents=True, exist_ok=True)
    if not replay and any(destination.iterdir()):
        raise FileExistsError("Select a fresh output folder")
    if program_file is None:
        programs = {m: (solver_root / m / "solver.py").read_bytes() for m in models}
    else:
        models = ("submission",)
        programs = {"submission": program_file.read_bytes()}
    refs = {
        m: np.load(destination / f"{m}.npz", allow_pickle=False) if replay else {}
        for m in models
    }
    metadata = json.loads((destination / "timing.json").read_text()) if replay else {}
    hashes = {m: hashlib.sha256(buf).hexdigest() for m, buf in programs.items()}
    cases = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for p, name in enumerate(suite.PRINTS, start=getattr(suite, "FIRST_PAGE", 0)):
            image = suite.sheet(name)
            for t, cut in enumerate(suite.CUTS):
                tiles, shape = suite.split(image, cut)
                unique = distinct(tiles)
                trials = []
                for repeat in range(REPEATS):
                    observed, source = deal(tiles, p + suite.SEED_OFFSET, t, repeat)
                    key = f"p{p}_c{t}_r{repeat}"
                    item = {
                        "key": key,
                        "page": name,
                        "tier": t + 1,
                        "repeat": repeat + 1,
                        "sha256": hashlib.sha256(observed).hexdigest(),
                        "results": {},
                    }
                    item["results"]["random"] = score(
                        np.arange(1, len(source) + 1).reshape(shape),
                        source,
                        unique,
                        shape,
                    )
                    for model, program in programs.items():
                        if replay:
                            job = None
                        else:
                            job = pool.submit(run, program, observed, shape)
                        trials.append((item, model, source, job))
                    cases.append(item)
                for item, model, source, job in trials:
                    key = item["key"]
                    if replay:
                        board, record = refs[model][key], metadata[key][model]
                    else:
                        board, record = job.result()
                    metrics, board = checked(board, source, unique, shape, record)
                    if record["status"] != "valid":
                        print("Failure", model, key, record, flush=True)
                        if np.any(board):
                            raise ValueError("Failure must have an empty board")
                    item["results"][model] = dict(status=record["status"], **metrics)
                    if not replay:
                        refs[model][key] = board
                        metadata.setdefault(key, {})[model] = record
                print(name, cut, "verified" if replay else "complete", flush=True)
    report = {"solvers": hashes, "cases": cases}
    if replay:
        if report != json.loads((destination / "scores.json").read_text()):
            raise ValueError("Replayed scores differ from archive")
        for archive in refs.values():
            archive.close()
    else:
        for name, answers in refs.items():
            np.savez_compressed(destination / f"{name}.npz", **answers)
        dump(destination / "timing.json", metadata)
        dump(destination / "scores.json", report)
    return report


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path)
    cli.add_argument(
        "--run",
        action="store_true",
        help="Execute the reviewed programs. Default only replays data.",
    )
    cli.add_argument(
        "--commercial",
        action="store_true",
        help="Use commercial dimensions and federal documents",
    )
    cli.add_argument("--workers", type=int, default=1)
    inputs = cli.add_mutually_exclusive_group()
    inputs.add_argument("--models", nargs="+", choices=MODELS, default=MODELS)
    inputs.add_argument(
        "--program", type=Path, help="One additional reviewed solver.py file"
    )
    args = cli.parse_args()
    suite = core
    if args.commercial:
        from ..commercial import cutters as suite
    result = evaluate(
        args.directory,
        args.models,
        args.workers,
        not args.run,
        args.program,
        suite=suite,
    )
    for model in result["solvers"]:
        scores = [case["results"][model] for case in result["cases"]]
        recall = np.mean([r["joins"] / r["possible"] for r in scores])
        absolute = np.mean([r["exact"] / r["distinct"] for r in scores])
        print(f"{model}   join recall {recall:.2%}   exact placement {absolute:.2%}")
