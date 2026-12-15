"""OpenRouter pilot. Only numeric measurements leave the process."""

import argparse
import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request
from decimal import Decimal
from pathlib import Path

from .mini import LETTERS, generate, letters

API = "https://openrouter.ai/api/v1/"


def allowed(entry):
    arch = entry["architecture"]
    return all("text" in arch[f"{side}_modalities"] for side in ("input", "output"))


def zero_price(entry):
    prices = entry["pricing"]
    return (
        entry["id"].endswith(":free")
        and "prompt" in prices
        and "completion" in prices
        and all(Decimal(str(x)) == 0 for x in prices.values())
    )


def catalog():
    with urllib.request.urlopen(API + "models", timeout=30) as response:
        return {m["id"]: m for m in json.load(response)["data"] if allowed(m)}


def prompt(costs):
    rows = [
        " ".join(
            [LETTERS[i], *["-" if j == i else f"{v:.2f}" for j, v in enumerate(row)]]
        )
        for i, row in enumerate(costs[:, :, 0])
    ]
    return (
        "Reassemble eight upright 1 mm square fragments left to right. A is leftmost. "
        "Each row gives the cost of attaching each column fragment to the RIGHT of the row fragment. "
        "Find a path starting with A using each letter once, minimizing the sum of seven directed costs. "
        "Do not return to A. Reply only with the eight letters in order, no explanation.\n"
        "    A B C D E F G H\n" + "\n".join(rows)
    )


def parse(output):
    if not isinstance(output, str):
        raise TypeError("expected a text response")
    result = re.sub(r"[,\s]", "", output.upper())
    if len(result) != 8 or not result.startswith("A") or set(result) != set(LETTERS):
        raise ValueError("invalid answer")
    return tuple(LETTERS.index(i) for i in result)


def run(model, seed, path, max_tokens=4096, direct=False):
    entry = catalog().get(model)
    if entry is None or not zero_price(entry):
        raise SystemExit(
            "This pilot requires a named :free text chat model with all prices zero."
        )
    key = os.getenv("OPENROUTER_API_KEY")
    if not key:
        raise SystemExit("Set OPENROUTER_API_KEY to enable an optional free run.")
    ep = generate(seed)
    question = prompt(ep.costs)
    request = {
        "model": model,
        "messages": [{"role": "user", "content": question}],
        "provider": {
            "allow_fallbacks": False,
            "max_price": {"prompt": 0, "completion": 0, "request": 0},
        },
        "max_tokens": max_tokens,
    }
    if direct:
        if "reasoning" not in entry["supported_parameters"]:
            raise SystemExit(
                "Direct mode requires support for the reasoning parameter."
            )
        request["reasoning"] = {"effort": "none"}
    req = urllib.request.Request(
        API + "chat/completions",
        data=json.dumps(request).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key},
    )
    record = {
        "requested": model,
        "seed": seed,
        "request": request,
        "prompt_sha256": hashlib.sha256(question.encode()).hexdigest(),
    }
    started = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=90) as response:
            body = json.load(response)
        if "error" in body:
            record.update(status="api_error", error_code=body["error"].get("code"))
        else:
            choice = body["choices"][0]
            usage = body.get("usage", {})
            record.update(
                model=body.get("model"),
                provider=body.get("provider"),
                finish=choice.get("finish_reason"),
                usage={
                    k: usage.get(k)
                    for k in ("prompt_tokens", "completion_tokens", "cost")
                },
            )
            try:
                order = parse(choice["message"].get("content"))
                record.update(
                    status="valid",
                    order=letters(order),
                    correct_joins=int(ep.rewards(order).sum()),
                )
            except (ValueError, TypeError):
                record.update(status="invalid", correct_joins=0)
    except urllib.error.HTTPError as error:
        record.update(status="http_error", http_code=error.code)
    except (
        urllib.error.URLError,
        TimeoutError,
        KeyError,
        ValueError,
        IndexError,
    ) as error:
        record.update(status="transport_or_schema_error", kind=type(error).__name__)
    record["seconds"] = round(time.monotonic() - started, 3)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=2) + "\n")
    print({k: v for k, v in record.items() if k != "request"})


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--model")
    mode.add_argument(
        "--export",
        type=Path,
        help="Write the model-neutral text prompt without an API call",
    )
    mode.add_argument(
        "--answer", type=Path, help="Score a saved text reply for this seed"
    )
    cli.add_argument("--seed", type=int, default=8000)
    cli.add_argument("--output", type=Path, default=Path("evidence/router.json"))
    cli.add_argument("--max-tokens", type=int, default=4096)
    cli.add_argument("--direct", action="store_true")
    args = cli.parse_args()
    if args.export:
        args.export.parent.mkdir(parents=True, exist_ok=True)
        args.export.write_text(prompt(generate(args.seed).costs))
    elif args.answer:
        episode = generate(args.seed)
        order = parse(args.answer.read_text())
        print(
            json.dumps(
                {
                    "seed": args.seed,
                    "order": letters(order),
                    "correct_joins": int(episode.rewards(order).sum()),
                }
            )
        )
    elif args.model:
        run(args.model, args.seed, args.output, args.max_tokens, args.direct)
    else:
        print(*[m for m, e in catalog().items() if zero_price(e)], sep="\n")
