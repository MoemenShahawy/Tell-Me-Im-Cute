"""Download and verify DTMIC's published DM-32UV firmware pairs."""

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen


REPO = "donttellmeimcute/DM32-nxdn-p25"
GITHUB = f"https://api.github.com/repos/{REPO}/"
DOWNLOAD = f"https://github.com/{REPO}/releases/download/"
SHA = re.compile(r"[0-9a-f]{40}\Z")
TAG = re.compile(r"v(\d{4}\.\d{2}\.\d{2}-([0-9a-f]{8}))\Z")
VARIANTS = {"full": "Full", "p25-phase2": "P25 Phase 2"}
SITE = Path(__file__).resolve().parent / "ui/site"


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def fetch(url, limit=12_000_000):
    req = Request(url, headers={"User-Agent": "Tell-Me-Im-Cute"})
    with urlopen(req, timeout=35) as response:
        body = response.read(limit + 1)
    if len(body) > limit:
        raise ValueError("An upstream file exceeded the expected size limit.")
    return body


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def json_write(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def release_head(release, commit):
    tag = release["tag_name"]
    match = TAG.fullmatch(tag)
    if not match or not SHA.fullmatch(commit) or not commit.startswith(match[2]):
        raise ValueError("The latest DTMIC release has an unsupported tag.")
    assets = {a["name"]: a.get("digest", "") for a in release["assets"]}
    files = {}
    for variant, stem in (("full", f"rfoundry-dm32-{match[1]}"), ("p25-phase2", f"rfoundry-dm32-{match[2]}-p25p2")):
        if variant != "full" and stem + ".bin" not in assets and stem + ".json" not in assets:
            continue
        pair = [stem + suffix for suffix in (".bin", ".json")]
        if not all(re.fullmatch(r"sha256:[a-f0-9]{64}", assets.get(name) or "") for name in pair):
            raise ValueError(f"The DTMIC {VARIANTS[variant]} release has an incomplete asset pair.")
        files[variant] = {name: assets[name][7:] for name in pair}
    return {"sha": commit, "tag": tag, "title": release.get("name") or tag,
            "date": release["published_at"], "assets": files}


def git_head():
    release = json.loads(fetch(GITHUB + "releases/latest"))
    tag = release["tag_name"]
    if not TAG.fullmatch(tag):
        raise ValueError("The latest DTMIC release has an unsupported tag.")
    commit = json.loads(fetch(GITHUB + "commits/" + tag))["sha"]
    return release_head(release, commit)


def compare(base, head):
    if not SHA.fullmatch(base) or not SHA.fullmatch(head):
        raise ValueError("A comparison needs two complete Git commit IDs.")
    commits, files = [], []
    for page in range(1, 11):
        query = urlencode({"per_page": 100, "page": page})
        result = json.loads(fetch(GITHUB + f"compare/{base}...{head}?{query}"))
        if page == 1:
            relation = result["status"]
            total = result["total_commits"]
            files = [{k: f[k] for k in ("filename", "previous_filename", "status", "additions", "deletions") if k in f}
                     for f in result.get("files", [])]
        batch = result["commits"]
        commits.extend({"sha": c["sha"], "message": c["commit"]["message"]} for c in batch)
        if not batch or len(commits) >= total:
            break
    return {"base": base, "head": head, "relation": relation, "commits": commits, "files": files,
            "commit_count": total, "complete_files": len(files) < 300, "docs_only": False}


def verify_pair(folder, commit, variant, name):
    manifest = read(folder / name)
    filename = Path(name).with_suffix(".bin").name
    raw = (folder / filename).read_bytes()
    boards = read(SITE / "data/flash-boards.json")
    board = boards["boards"]["dm32"]
    image, codec, ranges = (manifest[k] for k in ("image", "codec", "ranges"))
    start = board["app_base"]
    if (manifest["board"] != "dm32" or manifest["git_full"] != commit or manifest["git"] != commit[:8]
            or manifest["variant"] != variant or manifest["format"] != boards["manifest_format"]
            or filename != image["file"] or len(raw) != image["size"] or digest(raw) != image["sha256"]
            or len(ranges) != 1 or int(str(ranges[0]["addr"]), 0) != start or ranges[0]["size"] != len(raw)
            or codec["included"] is not False or codec["profile"] != board["codec"]["id"]
            or not 0 < len(raw) <= board["flash_end"] - start
            or any(start < addr + size and start + len(raw) > addr for addr, size in board["codec"]["windows"])):
        raise ValueError(f"The DTMIC {VARIANTS[variant]} firmware failed its manifest or flash layout checks.")
    return manifest


def verify(root, commit):
    catalog = read(root / "data/releases.json")["releases"]
    if not catalog or catalog[0]["variant"] != "full":
        raise ValueError("The saved release has no Full firmware.")
    for row in catalog:
        if row["variant"] not in VARIANTS:
            raise ValueError("Unknown saved firmware variant.")
        name = row["manifest"]
        if not re.fullmatch(r"firmware/rfoundry-dm32-[0-9a-z.\-]+\.json", name):
            raise ValueError("Invalid saved manifest filename.")
        manifest = verify_pair(root / "firmware", commit, row["variant"], Path(name).name)
        if row != catalog_row(manifest, row["name"]):
            raise ValueError("The saved catalog no longer matches its manifest.")
    return read(root / catalog[0]["manifest"])


def catalog_row(manifest, title):
    image = manifest["image"]
    entry = {key: manifest.get(key, "") for key in ("board", "variant", "git", "git_time", "version", "features", "off")}
    entry.update(name=title, image="firmware/" + image["file"],
                 manifest="firmware/" + Path(image["file"]).with_suffix(".json").name,
                 sha256=image["sha256"], size=image["size"])
    return entry


def prepare(root, head, progress, local=None):
    firmware = root / "firmware"
    firmware.mkdir()
    catalog, downloads = [], []
    for variant, assets in head["assets"].items():
        progress(f"Saving DTMIC {VARIANTS[variant]}")
        manifest_name = next(name for name in assets if name.endswith(".json"))
        for name, expected in assets.items():
            if not re.fullmatch(r"rfoundry-dm32-[0-9a-z.\-]+\.(bin|json)", name):
                raise ValueError("Invalid DTMIC release asset filename.")
            raw = (local / name).read_bytes() if local else fetch(DOWNLOAD + head["tag"] + "/" + name, 2_000_000)
            if digest(raw) != expected:
                raise ValueError(f"GitHub checksum mismatch for {name}.")
            (firmware / name).write_bytes(raw)
        manifest = verify_pair(firmware, head["sha"], variant, manifest_name)
        row = catalog_row(manifest, head["title"])
        catalog.append(row)
        downloads.append({"label": VARIANTS[variant], "bin": row["image"], "manifest": row["manifest"]})
    (root / "data").mkdir()
    json_write(root / "data/releases.json", {"releases": catalog})
    verify(root, head["sha"])
    json_write(root / "build.json", {key: head[key] for key in ("sha", "tag", "title", "date")} |
               {"prepared": timestamp(), "downloads": downloads})
