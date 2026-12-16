"""Collect one solver per selected OpenRouter ID with explicit spending opt-in. Never executes responses."""

import argparse
import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path

from .. import OPENROUTER_API as API
from ..size_ladder.evaluate import dump

TASK = Path("evidence/hosted/TASK.md")
LIMIT = 16000


def make_request(model, prices, prompt, *, low=False, edge=False):
    rates = {
        field: float(Decimal(prices.get(field, "0")) * factor)
        for field, factor in [
            ("prompt", 1000000),
            ("completion", 1000000),
            ("request", 1),
        ]
    }
    return {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 4096 if edge else 10000 if low else LIMIT,
        "reasoning": {"effort": "low" if low or edge else "medium", "exclude": True},
        "provider": {"allow_fallbacks": False, "max_price": rates},
    }


def extract(code):
    fenced = re.fullmatch(
        r"\s*```(?:python|py)?\s*\n(.*?)\n```\s*", code, re.DOTALL | re.IGNORECASE
    )
    return (fenced[1] if fenced else code).rstrip() + "\n"


def collect(out, request):
    model = request["model"]
    folder = out / model
    folder.mkdir(parents=True)
    payload = json.dumps(request, sort_keys=True).encode()
    req = urllib.request.Request(
        API + "chat/completions",
        data=payload,
        headers={
            "Authorization": "Bearer " + os.environ["OPENROUTER_API_KEY"],
            "Content-Type": "application/json",
        },
    )
    info = {
        "requested": model,
        "sha256_request": hashlib.sha256(payload).hexdigest(),
        "start": time.time(),
    }
    start = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=480) as response:
            body = json.load(response)
        if "error" in body:
            info.update(status="api_error", code=body["error"].get("code"))
        else:
            choice = body["choices"][0]
            usage = body.get("usage", {})
            content = choice["message"].get("content") or ""
            info.update(
                status="returned",
                reported=body.get("model"),
                provider=body.get("provider"),
                finish=choice.get("finish_reason"),
                usage={
                    k: usage.get(k)
                    for k in ("prompt_tokens", "completion_tokens", "cost")
                },
                response_sha256=hashlib.sha256(content.encode()).hexdigest(),
            )
            (folder / "response.txt").write_text(content)
            code = extract(content)
            (folder / "solver.py").write_text(code)
            info["solver_sha256"] = hashlib.sha256(code.encode()).hexdigest()
    except urllib.error.HTTPError as exc:
        info.update(status="http_error", code=exc.code)
        try:
            message = json.load(exc)["error"]["message"]
        except (ValueError, KeyError, TypeError):
            message = ""
        if isinstance(message, str) and os.environ["OPENROUTER_API_KEY"] not in message:
            info["detail"] = message[:240]
    except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
        info.update(status="transport_error", kind=type(exc).__name__)
    info["seconds"] = round(time.monotonic() - start, 3)
    dump(folder / "receipt.json", info)
    print(
        model,
        info["status"],
        info.get("code"),
        info.get("finish"),
        info.get("usage", {}).get("cost"),
        flush=True,
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument("models", nargs="+")
    condition = cli.add_mutually_exclusive_group()
    condition.add_argument(
        "--edge",
        action="store_true",
        help="Collect seam costs for the horizontal assembler",
    )
    condition.add_argument(
        "--low",
        action="store_true",
        help="Request low effort with a 10,000-token limit",
    )
    cli.add_argument("--allow-paid", action="store_true")
    cli.add_argument("--budget", type=Decimal, default=Decimal(0))
    args = cli.parse_args()
    if len(set(args.models)) != len(args.models):
        cli.error("Duplicate model")
    with urllib.request.urlopen(API + "models", timeout=30) as response:
        catalog = {m["id"]: m for m in json.load(response)["data"]}
    requests = []
    bound = Decimal(0)
    prompt = (Path("evidence/edge/TASK.md") if args.edge else TASK).read_text()
    for model in args.models:
        if (
            model not in catalog
            or not re.fullmatch(r"[a-z0-9.-]+/[a-z0-9.-]+", model)
            or ".." in model
        ):
            cli.error(f"Review catalog ID {model}")
        m = catalog[model]
        if "reasoning" not in m["supported_parameters"]:
            cli.error("Expected reasoning support")
        prices = m["pricing"]
        request = make_request(model, prices, prompt, low=args.low, edge=args.edge)
        bound += (
            Decimal(prices["prompt"]) * (len(prompt.encode()) + 1024)
            + Decimal(prices["completion"]) * request["max_tokens"]
            + Decimal(prices.get("request", "0"))
        )
        requests.append(request)
    print(f"Estimated cost ceiling at catalog prices, USD {bound:.5f}", flush=True)
    if not args.allow_paid:
        return
    if bound > args.budget or not os.getenv("OPENROUTER_API_KEY"):
        cli.error("Missing key or insufficient explicit budget")
    args.output.mkdir(parents=True, exist_ok=False)
    dump(args.output / "requests.json", requests)
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda r: collect(args.output, r), requests))


if __name__ == "__main__":
    main()
