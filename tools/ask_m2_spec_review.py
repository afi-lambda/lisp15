#!/usr/bin/env python3
"""Ask three OpenRouter models to review the M2 spec; save each answer verbatim."""
import json
import os
import re
import datetime
import urllib.request
import urllib.error

REPO = "/home/alain/lisp15"
PROMPT = os.path.join(REPO, "docs/review/prompt_m2-spec-review.md")
SPEC_MD = os.path.join(REPO, "docs/m2/M2-SPEC.md")
SPEC_JSON = os.path.join(REPO, "docs/m2/m2-spec.json")
OUTDIR = os.path.join(REPO, "docs/review")
MODELS = ["openai/gpt-6.2-astra", "anthropic/claude-opus-5.5",
          "~google/gemini-neon-latest"]

CONTEXT = """## The spec, prose

{mdspec}

## The spec, data

```json
{jsonspec}
```
"""


def key():
    for line in open("/home/alain/litellm-proxy/litellm.env"):
        if line.startswith("OPENROUTER_API_KEY="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit("no key")


def slug(m):
    return re.sub(r"[^a-z0-9.]+", "-", m.lstrip("~").lower()).strip("-")


def post(model, text, k):
    body = json.dumps({"model": model,
                       "messages": [{"role": "user", "content": text}]}).encode()
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions", data=body,
        headers={"Authorization": "Bearer " + k, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=1700) as r:
        return json.loads(r.read().decode(), strict=False)


def main():
    k = key()
    prompt = open(PROMPT).read()
    context = CONTEXT.format(mdspec=open(SPEC_MD).read(),
                             jsonspec=open(SPEC_JSON).read())
    text = prompt + "\n\n---\n\n" + context
    for model in MODELS:
        stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        try:
            data = post(model, text, k)
        except urllib.error.HTTPError as e:
            print(model, "HTTP", e.code, e.read().decode()[:400])
            continue
        except Exception as e:                                    # noqa: BLE001
            print(model, "failed:", repr(e)[:200])
            continue
        choice = data["choices"][0]["message"]["content"]
        usage = data.get("usage", {})
        path = os.path.join(OUTDIR, f"advice_m2-spec-{slug(model)}.md")
        with open(path, "w") as f:
            f.write(f"<!-- model: {model} | {stamp} | usage {json.dumps(usage)} -->\n\n")
            f.write(choice)
        print(path, usage.get("total_tokens"), usage.get("cost"),
              len(choice.split()), "words")


if __name__ == "__main__":
    main()
