"""manifest.csv: SHA-256 provenance for every raw data file and derived artifact.

Rows are keyed by repo-relative path, so re-hashing one dataset never drops
another dataset's rows.

Run from the repo root:  python src/manifest.py <dataset> <file> [<file> ...]
  e.g.                   python src/manifest.py own data/raw/own/test01.gdf
"""
import hashlib, json, os, sys
import pandas as pd

ROOT     = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MANIFEST = os.path.join(ROOT, "manifest.csv")
COLUMNS  = ["dataset", "path", "bytes", "sha256", "matches_upstream", "meta"]


def sha256(path, chunk=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def update(dataset, files, upstream=None, meta=None):
    """Hash files and upsert them into manifest.csv.

    upstream: optional {basename: sha256} published by the data source. When given,
    every file must match it; when omitted (our own recordings) the column is blank.
    meta: optional {path: dict} of provenance for derived files (e.g. model revision,
    normalisation mode), stored as a JSON string in the "meta" column."""
    rows = pd.DataFrame({
        "dataset": dataset,
        "path":    [os.path.relpath(os.path.abspath(f), ROOT).replace(os.sep, "/") for f in files],
        "bytes":   [os.path.getsize(f) for f in files],
        "sha256":  [sha256(f) for f in files],
    })
    if upstream is not None:
        rows["matches_upstream"] = [upstream.get(os.path.basename(p)) == h
                                    for p, h in zip(rows["path"], rows["sha256"])]
        bad = rows.loc[~rows["matches_upstream"], "path"].tolist()
        assert not bad, f"Checksum mismatch against upstream: {bad}"
    else:
        rows["matches_upstream"] = pd.NA
    rows["meta"] = [json.dumps((meta or {}).get(f), sort_keys=True) if (meta or {}).get(f) else pd.NA
                    for f in files]

    old = pd.read_csv(MANIFEST) if os.path.exists(MANIFEST) else pd.DataFrame(columns=COLUMNS)
    old = old.reindex(columns=COLUMNS)
    out = pd.concat([old[~old["path"].isin(rows["path"])], rows[COLUMNS]], ignore_index=True)
    out.sort_values(["dataset", "path"]).to_csv(MANIFEST, index=False)
    print(f"{len(rows)} {dataset} file(s) hashed -> manifest.csv"
          + (" (all match upstream checksums)" if upstream is not None else ""))
    return rows


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    update(sys.argv[1], sys.argv[2:])
