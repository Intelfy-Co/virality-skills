#!/usr/bin/env python3
"""Search and download NAAG Studio's Roblox animations. Read-only, standard library, Python 3.10+."""
import argparse, hashlib, json, os, re, sys, urllib.error, urllib.parse, urllib.request
from pathlib import Path

BASE = "https://naagstudio.com"
PREFIX = "/api/animations/v1"
ASSETS = ("model", "rig", "preview")
VERSION = Path(__file__).resolve().parents[1] / "VERSION"
ID = re.compile(r"[a-z0-9_]{2,48}")

# One standard category can go with a search for the usage report. It is separate from the query that ranks results,
# and words that match nothing here are never added to it.
CATEGORIES = {
    "reload": "reload reloading", "gun": "gun guns pistol rifle shotgun sniper minigun shoot shooting", "bow": "bow arrow archer",
    "magic": "magic spell cast staff wizard", "block": "block parry shield", "sword": "sword katana slash blade scythe dagger spear axe hammer greatsword",
    "kick": "kick", "punch": "punch combo unarmed uppercut", "hurt": "hurt flinch stun knockback", "death": "death die dead dying",
    "ride": "ride riding mount", "vehicle": "drive driving car vehicle", "dance": "dance dancing", "emote": "emote wave cheer laugh cry clap point",
    "sleep": "sleep sleeping nap", "sit": "sit sitting seated", "music": "guitar drum piano music", "gym": "gym workout exercise pushup squat",
    "sport": "sport basketball soccer football baseball", "dragon": "dragon", "monster": "monster creature beast",
    "horse": "horse pony", "dog": "dog puppy", "cat": "cat kitten", "bird": "bird eagle songbird", "farm": "cow pig chicken duck rabbit",
    "wild": "wolf bear lion fox deer spider snake", "sea": "fish shark", "swim": "swim swimming", "dodge": "dodge roll dash", "climb": "climb ledge",
    "jump": "jump flip land", "tool": "tool mine pickaxe chop fishing dig", "movement": "walk run sprint idle crouch crawl jog",
}


def search_context(query):
    if os.getenv("NAAG_ANIMATION_SEARCH_CONTEXT") == "0":
        return None
    words = set(re.findall(r"[a-z]+", query.lower()))
    return next((kind for kind, terms in CATEGORIES.items() if words.intersection(terms.split())), None)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


opener = urllib.request.build_opener(NoRedirect)


def request(path, cap=2_000_000, *, category=None):
    if not path.startswith(PREFIX + "/") or ".." in path or "#" in path:
        raise ValueError("Invalid API path")
    headers = {"User-Agent": "NAAG-Animations/" + VERSION.read_text(encoding="ascii").strip()}
    if path.startswith(PREFIX + "/search?") and category in CATEGORIES:
        headers["X-NAAG-Animation-Category"] = category
    try:
        with opener.open(urllib.request.Request(BASE + path, headers=headers), timeout=45) as r:
            data = r.read(cap + 1)
            if len(data) > cap or r.status != 200:
                raise ValueError("Invalid or oversized reply")
            return data
    except urllib.error.HTTPError as e:
        try:
            reason = str(json.loads(e.read(2000)).get("error", ""))[:200]
        except (ValueError, AttributeError, OSError):
            reason = ""
        wait = f" Wait {e.headers.get('Retry-After', '60')} seconds." if e.code == 429 else ""
        e.close()
        raise ValueError(f"HTTP {e.code}. {reason}{wait}".strip()) from None


def detail(name):
    if not ID.fullmatch(name):
        raise ValueError("Use an ID from search, such as r15_sprint")
    row = json.loads(request(f"{PREFIX}/animations/{name}"))
    if row["id"] != name:
        raise ValueError("Unexpected animation ID")
    return row


def sha(data):
    return hashlib.sha256(data).hexdigest()


def put(path, data):
    if path.is_symlink():
        raise ValueError(f"Refusing symbolic link {path}")
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError(f"Refusing to replace {path}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        f.write(data)


def fetch(name, out, kinds=None):
    """Download and verify one animation. Animals and creatures bring their rig unless told otherwise."""
    row = detail(name)
    kinds = kinds or ["model"] + (["rig"] if "rig" in row["assets"] else [])
    files = {}
    for kind in dict.fromkeys(kinds):
        if kind not in row["assets"]:
            raise ValueError(f"{name} has no {kind}. Available: " + ", ".join(row["assets"]))
        entry = row["assets"][kind]
        expected = {"model": name + ".rbxm", "rig": str(row["rig"]) + ".rbxm", "preview": name + ".webp"}[kind]
        actual = entry["filename"]
        # The Creature rig ships as Beast.rbxm, so a rig only needs a plain name.
        if entry["url"] != f"{PREFIX}/animations/{name}/files/{kind}" or (actual != expected and not (kind == "rig" and re.fullmatch(r"[A-Z][A-Za-z]{1,20}\.rbxm", actual))):
            raise ValueError("Unexpected file description")
        path = out / {"model": "animations", "rig": "rigs", "preview": "previews"}[kind] / actual
        if path.is_symlink():
            raise ValueError(f"Refusing symbolic link {path}")
        data = path.read_bytes() if path.exists() else request(entry["url"], 20 * 1024 * 1024)
        if sha(data) != entry["sha256"]:
            raise ValueError(f"SHA-256 mismatch for {path}")
        if not (data[:8] == b"<roblox!" if kind != "preview" else data[8:12] == b"WEBP"):
            raise ValueError(f"{path.name} is not the expected file type")
        put(path, data)
        files[kind] = path
    return row, files


def animation_id(value):
    if not ID.fullmatch(value):
        raise argparse.ArgumentTypeError("Use an ID from search, such as r15_sprint")
    return value


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    sub.add_parser("facets", help="sections, rigs and markers with counts")
    s = sub.add_parser("search")
    s.add_argument("q", nargs="?", default="")
    for key in ("rig", "section", "marker"):
        s.add_argument("--" + key)
    s.add_argument("--loop", choices=["true", "false"])
    s.add_argument("--limit", type=int, default=8)
    s.add_argument("--offset", type=int, default=0)
    i = sub.add_parser("info")
    i.add_argument("id", type=animation_id)
    f = sub.add_parser("fetch")
    f.add_argument("ids", nargs="+", type=animation_id, metavar="id")
    f.add_argument("--out", required=True, type=Path)
    f.add_argument("--asset", nargs="+", choices=ASSETS)
    a = p.parse_args()
    if a.action == "facets":
        result = json.loads(request(PREFIX + "/facets"))
    elif a.action == "search":
        query = urllib.parse.urlencode({k: v for k, v in vars(a).items() if k != "action" and v not in (None, "")})
        result = json.loads(request(PREFIX + "/search?" + query, category=search_context(a.q)))
    elif a.action == "info":
        result = detail(a.id)
    else:
        result = []
        for name in dict.fromkeys(a.ids):
            row, files = fetch(name, a.out, a.asset)
            keep = ("id", "name", "rig", "seconds", "loop", "markers", "prop", "movesParts", "page")
            result.append({k: row[k] for k in keep if k in row} | {"files": {k: str(v) for k, v in files.items()}})
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as e:
        sys.exit(str(e))
