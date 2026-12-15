"""Short local smoke benchmark. No personal data or cloud requests."""

import json, urllib.request, time


def call(route, data=None):
    with urllib.request.urlopen(
        "http://127.0.0.1:11434/api/" + route,
        json.dumps(data).encode() if data else None,
        timeout=180,
    ) as r:
        return json.load(r)


for model in ("llama3.2:latest", "llama3:latest", "mistral:latest"):
    try:
        start = time.monotonic()
        out = call(
            "chat",
            dict(
                model=model,
                messages=[
                    dict(
                        role="user",
                        content="In two short numbered steps, help me start studying SQL. Be friendly.",
                    )
                ],
                stream=False,
                options={"temperature": 0, "num_predict": 95, "num_ctx": 2048},
                keep_alive="1m",
            ),
        )
        print(
            model,
            round(time.monotonic() - start, 2),
            round(out["eval_count"] * 1e9 / out["eval_duration"], 1),
            out["message"]["content"],
            flush=True,
        )
    except Exception as e:
        print(model, str(e), flush=True)
