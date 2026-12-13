"""Build the skill fallback from checksummed public downloads, excluding the PNGs."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import zipfile

SKILL = Path(__file__).resolve().parents[1] / "skills/roblox-ui-packs"
sys.path.insert(0, str(SKILL / "scripts"))
import packs


def write(z, name, data, compression=zipfile.ZIP_DEFLATED):
    z.writestr(zipfile.ZipInfo(name), data, compress_type=compression)


def build(release):
    catalog = packs.request("/catalog.json")
    games = packs.request("/games.json")
    published = json.loads(catalog)
    remaining = len(published["packs"])
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as bundle:
        write(bundle, "catalog.json", catalog)
        write(bundle, "games.json", games)
        for game in json.loads(games)["games"]:
            uid = int(game["universeId"])
            index_path = f"packs/{uid}/index.json"
            entries = []
            for public in published["packs"]:
                if public["universeId"] != uid:
                    continue
                remaining -= 1
                path = f"packs/{uid}/{public['slug']}/v{int(public['version'])}.zip"
                if public["path"] != path or not re.fullmatch(packs.SLUG, public["slug"]):
                    raise ValueError("Invalid public pack path")
                data = (release / path).read_bytes()
                if hashlib.sha256(data).hexdigest() != public["sha256"]:
                    raise ValueError(f"Not the published archive: {path}")
                slim = io.BytesIO()
                with zipfile.ZipFile(io.BytesIO(data)) as original, zipfile.ZipFile(slim, "w") as target:
                    meta = json.loads(original.read("pack.json"))
                    names = ["pack.json", "tokens.json", "layout.json"] + [f"art/{s}.svg" for s in meta["art"]]
                    for name in sorted(names):
                        write(target, name, original.read(name))
                blob = slim.getvalue()
                write(bundle, path, blob, zipfile.ZIP_STORED)
                entry = dict(public, parts=meta["parts"], art=meta["art"],
                             bundledBytes=len(blob), bundledSha256=hashlib.sha256(blob).hexdigest())
                entries.append(entry)
            result = dict(game=game["name"], universeId=uid, packs=entries,
                          disclaimer=published["disclaimer"])
            write(bundle, index_path, json.dumps(result, separators=(",", ":")).encode())
    if remaining:
        raise ValueError("Missing public packs")
    (SKILL / "assets/public-packs.zip").write_bytes(buf.getvalue())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path, help="Staged copy of the public UI release")
    build(parser.parse_args().release)
