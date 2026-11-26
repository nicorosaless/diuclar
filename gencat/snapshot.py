"""Download a frozen snapshot of the Gencat procedures catalogue (SODA API, no key).

Writes data/snapshot-YYYY-MM-DD/mpt8-vn6c.json plus manifest.json (date, rows, sha256),
following the snapshot convention in docs/mcp.md so the MCP and this engine share data.
"""
import argparse
import datetime as dt
import hashlib
import json
import pathlib
import urllib.parse
import urllib.request

BASE = "https://analisi.transparenciacatalunya.cat/resource/{}.json"
DATASETS = {"mpt8-vn6c": "Tràmits de la Generalitat de Catalunya"}
PAGE = 10000
ROOT = pathlib.Path(__file__).resolve().parent.parent / "data"


def fetch(dataset):
    rows, offset = [], 0
    while True:
        query = urllib.parse.urlencode({"$limit": PAGE, "$offset": offset, "$order": ":id"})
        with urllib.request.urlopen(f"{BASE.format(dataset)}?{query}", timeout=120) as r:
            page = json.load(r)
        rows += page
        print(f"{dataset}: {len(rows)} rows", flush=True)
        if len(page) < PAGE:
            return rows
        offset += PAGE


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", default=dt.date.today().isoformat())
    args = parser.parse_args()
    out = ROOT / f"snapshot-{args.date}"
    out.mkdir(parents=True, exist_ok=True)
    manifest = {"date": args.date, "source": "analisi.transparenciacatalunya.cat",
                "license": "Llicència oberta d'ús d'informació - Catalunya", "files": {}}
    for dataset, title in DATASETS.items():
        data = json.dumps(fetch(dataset), ensure_ascii=False).encode()
        (out / f"{dataset}.json").write_bytes(data)
        manifest["files"][f"{dataset}.json"] = {
            "title": title, "rows": len(json.loads(data)),
            "sha256": hashlib.sha256(data).hexdigest(), "url": BASE.format(dataset)}
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
