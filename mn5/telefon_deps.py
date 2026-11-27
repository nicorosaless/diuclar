"""Which packages gencat.telefon_mcp needs that this Python lacks (run it inside the vLLM container).

    run python3 mn5/telefon_deps.py

Prints the ones to install into $WORK/pylib from the laptop, for example
`uv pip install --python-version 3.12 --target pylib --no-deps <list>` and then `mn5/sync.sh push`.
pylib comes first on PYTHONPATH, so only add what is missing: a pure-Python package that shadows a
container one (pydantic over pydantic_core, for example) can break it.
Standard library only, so it runs before anything is installed.
"""
import importlib.metadata as md
import sys

# Measured with `python -m gencat.telefon_mcp` (MCP_RETRIEVER=bm25) in a clean venv: these are all the
# third-party distributions it imports. NATIVE ones must come from the container.
PURE = {
    "mcp": "1.30.0", "starlette": "1.10.0", "uvicorn": "0.54.0", "h11": "0.16.0", "anyio": "4.16.0",
    "httpx": "0.28.1", "httpcore": "1.0.9", "httpx-sse": "0.4.3", "certifi": "2026.11.20", "idna": "3.20",
    "sse-starlette": "3.7.1", "python-multipart": "0.0.34", "pydantic": "2.14.4", "pydantic-settings": "2.16.3",
    "python-dotenv": "1.2.4", "annotated-types": "0.8.0", "typing-inspection": "0.4.5",
    "typing_extensions": "4.16.0", "jsonschema": "4.26.0", "jsonschema-specifications": "2025.9.1",
    "referencing": "0.37.0", "attrs": "26.1.0", "rich": "15.0.0", "Pygments": "2.21.0", "click": "8.5.1",
    "beautifulsoup4": "4.15.0", "soupsieve": "4.1.3", "pypdf": "6.21.4", "truststore": "0.10.5",
}
NATIVE = {"numpy": "2.5.5", "pydantic_core": "2.50.5", "rpds-py": "2026.9.1"}
# Only for MCP_RETRIEVER=hybrid; without them the server falls back to BM25 with a warning.
HYBRID = {"torch": None, "transformers": None, "sentence-transformers": None}


def version(name):
    try:
        return md.version(name)
    except md.PackageNotFoundError:
        return None


def main():
    missing = []
    print(f"Python {sys.version.split()[0]}")
    for group, pins in (("pure", PURE), ("native", NATIVE), ("hybrid", HYBRID)):
        for name, pin in pins.items():
            have = version(name)
            mark = "ok" if have else "FALTA"
            if have and pin and have.split(".")[:2] != pin.split(".")[:2]:
                mark = f"versió diferent (provat amb {pin})"
            print(f"  {group:7s} {name:26s} {have or '-':14s} {mark}")
            if not have and group == "pure":
                missing.append(f"{name}=={pin}")
    if missing:
        print("\nInstal·la a pylib:\n  " + " ".join(missing))
    return 0


if __name__ == "__main__":
    sys.exit(main())
