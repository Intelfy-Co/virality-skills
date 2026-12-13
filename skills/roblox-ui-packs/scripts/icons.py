#!/usr/bin/env python3
"""Show the selected game's two Intelfy icon styles without network access."""
import argparse
import base64
from html import escape
import json
from pathlib import Path
import re
import tempfile

import packs


STYLES = ("Simple", "Refined")


def is_control(name, key):
    # In these HUDs the assets are an underline and a banner respectively.
    if (name, key) in {("Horror Stories", "pencil"), ("Half Punch", "scroll")}:
        return False
    return not (key.startswith(("rim", "corner", "trim")) or key.endswith("-tag")
                or key in {"stud", "border", "stripes", "ticks", "arcs", "hotkey", "keycap", "small-scroll", "hud-gloss"})


def comparison(name, rows):
    """Align identical motifs, wrapping both styles together on larger sheets."""
    keys = [key for key in rows[0] if is_control(name, key)]
    if not keys:
        raise ValueError("No icon controls available")
    title = escape(name)
    height = 102 + 292 * ((len(keys) + 5) // 6)
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
           f'width="960" height="{height}" viewBox="0 0 960 {height}" font-family="Arial,sans-serif">',
           '<rect width="100%" height="100%" rx="18" fill="#f6f4ee"/>',
           '<text x="26" y="30" font-size="14" font-weight="bold" fill="#ad4526">INTELFY  /  ICON STYLES</text>',
           f'<text x="25" y="66" font-size="28" font-weight="bold" fill="#25232a">{title}</text>']
    for start in range(0, len(keys), 6):
        group = keys[start:start+6]
        y = 90 + 292 * (start // 6)
        step = 728 / len(group)
        for col, key in enumerate(group):
            x = 204 + step * (col + .5)
            label = escape(key.replace("-", " ").title())
            svg.append(f'<text x="{x}" y="{y+14}" font-size="14" text-anchor="middle" fill="#4c4b55">{label}</text>')
        for j, (style, row) in enumerate(zip(STYLES, rows)):
            top = y + 28 + j * 124
            svg.extend([f'<rect x="22" y="{top}" width="916" height="114" rx="14" fill="#59687d"/>',
                        f'<rect x="22" y="{top}" width="175" height="114" rx="14" fill="#243047"/>',
                        f'<text x="44" y="{top+65}" font-size="23" font-weight="bold" fill="white">{j+1}. {style}</text>'])
            for col, key in enumerate(group):
                x = 204 + step * (col + .5)
                encoded = base64.b64encode(row[key]).decode("ascii")
                svg.append(f'<image x="{x-44}" y="{top+13}" width="88" height="88" '
                           f'xlink:href="data:image/svg+xml;base64,{encoded}"/>')
    return "".join(svg) + "</svg>"


def gallery(game, out):
    uid, _ = packs.resolve(game.strip(), bundled=True)
    base = f"/packs/{uid}/"
    index = json.loads(packs.bundled_request(base + "index.json"))
    if index["universeId"] != uid:
        raise ValueError("Wrong game index")
    choices, rows = [], []
    with tempfile.TemporaryDirectory() as tmp:
        for number, style in enumerate(STYLES, 1):
            matches = [p for p in index["packs"] if p.get("styleName") == style]
            if len(matches) != 1:
                raise ValueError(f"Expected one {style} sheet for this game. Check the installed snapshot.")
            entry = matches[0]
            if not re.fullmatch(packs.SLUG, entry["slug"]):
                raise ValueError("Invalid icon pack slug")
            folder = Path(tmp) / style
            blob = packs.bundled_request(base + "{slug}/v{version}.zip".format(**entry))
            packs.unpack(blob, entry, uid, folder, bundled=True)
            meta = json.loads((folder / "pack.json").read_bytes())
            if meta["styleName"] != style or meta["art"] != entry["art"]:
                raise ValueError("Incorrect icon metadata")
            row = {k: (folder / "art" / (k + ".svg")).read_bytes() for k in meta["art"]}
            if rows and row.keys() != rows[0].keys():
                raise ValueError("Icon sets do not match")
            rows.append(row)
            choices.append(dict(number=number, game=index["game"], universeId=uid,
                                styleName=style, slug=entry["slug"], version=entry["version"],
                                sha256=entry["sha256"], bundled=True))
    svg = comparison(index["game"], rows)
    out.mkdir(parents=True, exist_ok=False)
    (out / "comparison.svg").write_text(svg, encoding="utf-8")
    (out / "choices.json").write_text(json.dumps(choices, ensure_ascii=False, indent=2), encoding="utf-8")
    html = ('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            '<title>Intelfy · Choose an icon style</title><style>body{font:16px/1.5 system-ui;'
            'max-width:960px;margin:4vh auto;padding:0 1rem;color:#25232a}svg{width:100%;height:auto}'
            'footer{font-size:13px;color:#686674;margin-top:2rem}</style>' + svg +
            '<p>Reply with <b>1</b> for Simple or <b>2</b> for Refined.</p><footer>' +
            escape(index["disclaimer"]) + '</footer>')
    (out / "index.html").write_text(html, encoding="utf-8")
    return dict(gallery=str((out / "index.html").resolve()), image=str((out / "comparison.svg").resolve()),
                bundled=True, choices=choices)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", help="Exact game title or universe ID")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(gallery(args.game, args.out), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(packs.run_cli(main))
