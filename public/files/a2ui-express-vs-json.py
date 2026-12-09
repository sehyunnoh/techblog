"""Compile two A2UI Express blocks to v1.0 wire JSON and compare sizes.

Used by the guide "What Is A2UI? Google's Protocol for Agent-Generated UI".

Setup (Python 3.10+):
    python -m venv venv
    venv/bin/pip install a2ui-agent-sdk==0.13.0      # Windows: venv\\Scripts\\pip
    venv/bin/python a2ui-express-vs-json.py

The script downloads the v1.0 Basic Catalog from a2ui.org, then:
  1. prints the size of the system-prompt snippet the SDK generates for the
     Express and Direct JSON inference formats,
  2. compiles two Express examples taken from the A2UI docs and blog into
     wire messages and compares character counts,
  3. shows that a component missing from the catalog is rejected at compile time.

Sizes are characters, not model tokens: no tokenizer is involved.
"""

import json
import os
import platform
import tempfile
import time
import urllib.request

import a2ui.inference_formats as formats
from a2ui.core.schema.v1_0.renderer_capabilities import A2uiRendererCapabilities
from a2ui.processor import A2uiGenerator, CatalogConfig

CATALOG_URL = "https://a2ui.org/specification/v1_0/catalogs/basic/catalog.json"

EXAMPLES = {
    # From https://a2ui.org/concepts/inference-formats/
    "boarding card (docs)": """<a2ui>
$/flight/number = "NH 105"
$/flight/gate = "B12"
root = Card(
  Column([
    Text($/flight/number),
    Text($/flight/gate, "caption"),
    Button(Text("Board now"), action=Event("check_in", {flight: $/flight/number}))
  ])
)
</a2ui>""",
    # From https://developers.googleblog.com/fast-reliable-a2ui/
    "notification card (blog)": """<a2ui>
$/description="Get alerts for order status changes"
$/icon="check"
$/title="Enable notification"
root=Card(main_column)
main_column=Column([icon, title, description, actions], _, "center")
icon=Icon($/icon)
title=Text($/title)
description=Text($/description, "body")
actions=Row([yes_btn, no_btn], "center")
yes_btn_text=Text("Yes")
yes_btn=Button(yes_btn_text, _, Event("accept", {}))
no_btn_text=Text("No")
no_btn=Button(no_btn_text, _, Event("decline", {}))
</a2ui>""",
}

BAD = """<a2ui>
root = Card(Column([Text("Pay now"), Script("alert(1)")]))
</a2ui>"""


def main() -> None:
    from importlib.metadata import version

    print(f"python {platform.python_version()}, a2ui-agent-sdk {version('a2ui-agent-sdk')}, "
          f"a2ui-core {version('a2ui-core')}, {platform.system()} {platform.release()}")

    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "catalog.json")
        urllib.request.urlretrieve(CATALOG_URL, path)
        catalog = CatalogConfig.from_path(path)
        n_components = len(json.load(open(path, encoding="utf-8"))["components"])
    print(f"basic catalog: {n_components} components")

    caps = A2uiRendererCapabilities.model_validate({"1.0": {"supportedCatalogIds": [CATALOG_URL]}})
    gen = A2uiGenerator([catalog])
    express = gen.create_processor(caps, formats.ExpressFormatFactory())
    direct = gen.create_processor(caps, formats.DirectJsonFormatFactory())

    print("\n== System prompt snippet generated from the catalog ==")
    e, d = len(express.prompt_snippet), len(direct.prompt_snippet)
    print(f"Express:     {e:>6,} chars")
    print(f"Direct JSON: {d:>6,} chars  ({d / e:.2f}x Express)")

    print("\n== Express block vs compiled v1.0 wire JSON ==")
    for name, block in EXAMPLES.items():
        best = None
        for _ in range(20):
            t = time.perf_counter()
            parts = express.parse_response(block)
            dt = time.perf_counter() - t
            best = dt if best is None else min(best, dt)
        messages = [m for part in parts for m in (getattr(part, "a2ui", None) or [])]
        wire = [m.model_dump(by_alias=True, exclude_none=True, mode="json") for m in messages]
        body = block.split("<a2ui>")[1].split("</a2ui>")[0].strip()
        minified = json.dumps(wire, separators=(",", ":"))
        n_components = sum(len(m.get("createSurface", {}).get("components", [])) for m in wire)
        print(f"{name}: {n_components} components, Express {len(body)} chars, "
              f"minified JSON {len(minified)} chars ({len(minified) / len(body):.2f}x), "
              f"compile {best * 1000:.1f} ms (best of 20)")

    print("\n== A component that is not in the catalog ==")
    try:
        express.parse_response(BAD)
        print("accepted (unexpected)")
    except Exception as exc:  # the SDK raises a compilation/validation error
        print(f"rejected: {type(exc).__name__}: {str(exc)[:160]}")


if __name__ == "__main__":
    main()
