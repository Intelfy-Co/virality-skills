#!/usr/bin/env python3
"""Upload one animation to Roblox with Open Cloud, once, after the user has approved it. Rerun to resume or read the result."""
import argparse, json, os, re, secrets, sys, time, urllib.error, urllib.request
from pathlib import Path
from animations import animation_id, fetch, opener, put, sha


def cloud(route, body=None, boundary=None):
    key = os.environ.get("ROBLOX_OPEN_CLOUD_API_KEY", "").strip()
    if not key:
        raise ValueError("Missing ROBLOX_OPEN_CLOUD_API_KEY")
    headers = {"x-api-key": key}
    if body:
        headers["Content-Type"] = "multipart/form-data; boundary=" + boundary
    try:
        with opener.open(urllib.request.Request("https://apis.roblox.com/assets/v1/" + route, body, headers), timeout=45) as r:
            return json.loads(r.read(1_000_000))
    except urllib.error.HTTPError as e:
        e.close()
        raise ValueError(f"Roblox HTTP {e.code}. Check creator permissions and limits. No automatic retry.") from None


def publish(name, out, owner, creator):
    if not re.fullmatch(r"[1-9][0-9]{0,19}", creator):
        raise ValueError("Invalid creator ID")
    row, files = fetch(name, out, ["model"])
    data = files["model"].read_bytes()
    state = out / f"roblox-{owner}-{creator}" / name
    done, operation, marker = state / "animation.json", state / "operation.json", state / "submitted"
    if done.exists():
        return json.loads(done.read_text())
    if not operation.exists():
        if marker.exists():
            raise ValueError("Submission uncertain. Check Roblox before retrying to avoid a duplicate upload.")
        if not os.environ.get("ROBLOX_OPEN_CLOUD_API_KEY", "").strip():
            raise ValueError("Missing ROBLOX_OPEN_CLOUD_API_KEY")
        meta = {"assetType": "Animation", "displayName": row["name"][:50], "description": "NAAG Studio animation " + name,
                "creationContext": {"creator": {owner: creator}, "expectedPrice": 0}}
        b = secrets.token_hex(20)
        body = (f'--{b}\r\nContent-Disposition: form-data; name="request"\r\nContent-Type: application/json\r\n\r\n{json.dumps(meta)}'
                f'\r\n--{b}\r\nContent-Disposition: form-data; name="fileContent"; filename="{name}.rbxm"\r\nContent-Type: model/x-rbxm\r\n\r\n').encode() + data + f"\r\n--{b}--\r\n".encode()
        state.mkdir(parents=True, exist_ok=True)
        with marker.open("x") as f:
            f.write(sha(data))
        put(operation, json.dumps({"path": cloud("assets", body, b)["path"]}).encode())
    path = json.loads(operation.read_text())["path"]
    if not re.fullmatch(r"operations/[a-zA-Z0-9_-]+", path):
        raise ValueError("Invalid operation")
    for _ in range(20):
        reply = cloud(path)
        if reply.get("error"):
            raise ValueError("Roblox rejected the upload. Check the Creator Dashboard.")
        if reply.get("done"):
            asset = reply.get("response", {})
            number = str(asset.get("assetId", ""))
            if asset.get("assetType", "Animation").upper().removeprefix("ASSET_TYPE_") != "ANIMATION" or not number.isdigit():
                raise ValueError("Check the result in the Roblox Creator Dashboard")
            record = {"id": name, "animationId": "rbxassetid://" + number, owner: creator,
                      "moderation": asset.get("moderationResult", {}).get("moderationState", "unknown")}
            put(done, json.dumps(record).encode())
            return record
        time.sleep(3)
    raise ValueError("Upload pending. Run the same command to check the saved operation.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("id", type=animation_id)
    p.add_argument("--out", type=Path, required=True)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--group")
    g.add_argument("--user")
    a = p.parse_args()
    try:
        print(json.dumps(publish(a.id, a.out, "groupId" if a.group else "userId", a.group or a.user), indent=2))
    except (ValueError, OSError, KeyError) as e:
        sys.exit(str(e))
