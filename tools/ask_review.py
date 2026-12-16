#!/usr/bin/env python3
"""Ask three OpenRouter models to review a document; save each answer verbatim.

    .venv/bin/python tools/ask_review.py --prompt docs/review/prompt_x.md \
        --context docs/m2/M2-FIXTURES.md docs/m2/m2-fixtures.json \
        --out docs/review/advice_x

This replaces the one-off script behind the two earlier review rounds (the figure
set and the M2 spec); those rounds' prompts and answers are kept, the script is not.
"""

import argparse
import datetime
import json
import os
import re
import sys
import urllib.error
import urllib.request

MODELS = ["openai/gpt-6.2-astra", "anthropic/claude-opus-5.5",
          "~google/gemini-neon-latest"]
ENV = "/home/alain/litellm-proxy/litellm.env"


def key():
    for line in open(ENV):
        if line.startswith("OPENROUTER_API_KEY="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit("no OPENROUTER_API_KEY in " + ENV)


def slug(model):
    return re.sub(r"[^a-z0-9.]+", "-", model.lstrip("~").lower()).strip("-")


EFFORT = {"effort": "high"}


def post(model, text, k, effort=None, max_tokens=None):
    payload = {"model": model, "messages": [{"role": "user", "content": text}]}
    if max_tokens:
        # OpenRouter reserves the worst case against the balance before it runs, so an
        # unbounded completion can be refused on a request this account can easily afford
        payload["max_tokens"] = max_tokens
    if effort:
        payload["reasoning"] = {"effort": effort}
    body = json.dumps(payload).encode()
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions", data=body,
        headers={"Authorization": "Bearer " + k, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=1700) as r:
        return json.loads(r.read().decode(), strict=False)


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--context", nargs="+", default=[])
    ap.add_argument("--out", required=True, help="path prefix, e.g. docs/review/advice_x")
    ap.add_argument("--models", nargs="*", default=MODELS)
    ap.add_argument("--effort", default=None,
                    help="reasoning effort for models that take it: low, medium, high")
    ap.add_argument("--max-tokens", type=int, default=16000,
                    help="completion ceiling; OpenRouter reserves it up front")
    args = ap.parse_args(argv)

    text = open(args.prompt).read()
    for path in args.context:
        text += f"\n\n---\n\n## {os.path.basename(path)}\n\n```\n{open(path).read()}\n```\n"
    k = key()
    for model in args.models:
        stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        try:
            data = post(model, text, k, args.effort, args.max_tokens)
        except urllib.error.HTTPError as e:
            print(model, "HTTP", e.code, e.read().decode()[:300])
            continue
        except Exception as e:                                     # noqa: BLE001
            print(model, "failed:", repr(e)[:200])
            continue
        answer = data["choices"][0]["message"]["content"]
        usage = data.get("usage", {})
        path = f"{args.out}-{slug(model)}.md"
        with open(path, "w") as f:
            f.write(f"<!-- model: {model} | {stamp} | usage {json.dumps(usage)} -->\n\n")
            f.write(answer)
        print(path, usage.get("total_tokens"), usage.get("cost"),
              len(answer.split()), "words")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
