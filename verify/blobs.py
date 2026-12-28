"""Large files kept outside git: pinned by SHA-256 in suite/blobs.json, stored in this repository's `data` release.

A file too large for git (a molecule's integrals, a large entry's artifact) is never committed. It is uploaded once
as an asset of the `data` pre-release, named `<sha256>.<ext>`, and never overwritten. suite/blobs.json pins it: its
SHA-256, size, format, asset URL, licence, citation and provenance (schema: schemas/blobs.schema.json, pinned in
schemas/PINS.json). A task file or an envelope then names the file by its hash alone. Issue #484 has the design.

`fetch(sha256)` returns a local path to the pinned file:

1. the cache: `$SYNTH_BLOB_CACHE/<sha256>.<ext>`, by default `~/.cache/synthesis-challenge/blobs/`;
2. else the pin's URL, which must be HTTPS on github.com, and every redirect on GitHub's release-asset hosts
   (ALLOWED_HOSTS). The download is streamed into a temporary file in the cache directory, refused as soon as it
   passes the pinned size, and renamed into the cache only once its size and SHA-256 match the pin.

A cached file is hashed once per process (keyed by its inode, size and modification time), so it is always checked
before it is used, and a large file is not hashed again on every read. With `SYNTH_BLOB_OFFLINE=1`, or with no network,
a file missing from the cache raises BlobError naming the file, the URL and the command that fetches it.

Arrays are read with `numpy.load(..., allow_pickle=False)` after the archive's members and unpacked size are checked;
nothing here unpickles anything. numpy is imported only by `load`, so the pins and `fetch` need the standard library
alone.

    python verify/blobs.py list                 # the pinned files, and which are cached
    python verify/blobs.py fetch [SHA256 ...]   # fetch into the cache (every pinned file without arguments)
    python verify/blobs.py check                # download every pinned file afresh and check it (reverify.yml)

A pin may name its own release `tag`; without one it is an asset of the top-level `release.tag`. GitHub takes at most
1,000 assets per release, so artifacts can be spread over further releases (`artifacts-1`, ...) without touching the
pins already made. `release_usage` counts the assets and bytes pinned per release; `list` and `check` print them and
warn once a release holds WARN_ASSETS assets or the pins come to WARN_BYTES, well before GitHub's limit.
"""

import argparse
import hashlib
import json
import os
import pathlib
import re
import socket
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import zipfile

import envelope_schema

ROOT = pathlib.Path(__file__).resolve().parent.parent
BLOBS_FILE = ROOT / "suite" / "blobs.json"
SCHEMA_NAME = "blobs.schema.json"
SHA256_RE = re.compile(r"[0-9a-f]{64}")
# The file extension of each format: an asset is named <sha256><ext>.
FORMATS = {"npz": ".npz", "json": ".json", "text": ".txt"}
ROLES = ("task-data", "artifact")
# github.com serves .../releases/download/<tag>/<asset> as a redirect to a signed URL on the release-asset host:
# release-assets.githubusercontent.com today (checked 2026-12-28), objects.githubusercontent.com before it.
ALLOWED_HOSTS = frozenset({"github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com"})
ALLOWED_SCHEMES = frozenset({"https"})
# Where an asset of the release is served. A pin's URL must be this one: every blob comes from the release.
RELEASE_URL = "https://github.com/{repository}/releases/download/{tag}/{name}"
# The largest file a pin may declare, and the most an .npz may unpack to.
MAX_BLOB_BYTES = 512 * 1024 * 1024
MAX_UNPACKED_BYTES = 2 * 1024 * 1024 * 1024
# When to start a new release, or think again about the store (issue #484): GitHub refuses the 1,001st asset of a
# release, and has no cap on the bytes of one; 2 GB is where a second copy and a budget become worth deciding.
WARN_ASSETS = 500
WARN_BYTES = 2_000_000_000
TIMEOUT_SECONDS = 60
CHUNK = 1024 * 1024
OFFLINE_ENV = "SYNTH_BLOB_OFFLINE"
CACHE_ENV = "SYNTH_BLOB_CACHE"

_HASHED = {}  # {(path, device, inode, size, mtime_ns): sha256} of the cached files checked in this process


class BlobError(RuntimeError):
    """A pinned file that cannot be had or does not match its pin: a fault of the store, never of an entry."""


def cache_dir():
    """The blob cache directory: $SYNTH_BLOB_CACHE, else ~/.cache/synthesis-challenge/blobs."""
    env = os.environ.get(CACHE_ENV)
    return pathlib.Path(env) if env else pathlib.Path.home() / ".cache" / "synthesis-challenge" / "blobs"


def load_pins(path=None):
    """{sha256: pin} from suite/blobs.json (or `path`), after checking it against its schema and the rules below.

    A malformed pin file is a fault in trusted data and raises BlobError.
    """
    path = pathlib.Path(path or BLOBS_FILE)
    try:
        doc = json.loads(path.read_bytes())
    except (OSError, ValueError) as e:
        raise BlobError(f"{path.name} cannot be read: {e}") from None
    problems = envelope_schema.errors(doc, envelope_schema.load(SCHEMA_NAME))
    if problems:
        raise BlobError(f"{path.name} does not match schemas/{SCHEMA_NAME}: " + "; ".join(problems[:5]))
    pins = {}
    for pin in doc["blobs"]:
        sha = pin["sha256"]
        ext = FORMATS[pin["format"]]
        why = None
        if sha in pins:
            why = "is pinned twice"
        elif pin["name"] != sha + ext:
            why = f"must be named {sha + ext!r}, its SHA-256 and the extension of its format"
        elif not 0 < pin["size"] <= MAX_BLOB_BYTES:
            why = f"has size {pin['size']}, outside 1 to {MAX_BLOB_BYTES} bytes"
        elif pin["url"] != release_url(doc["release"], pin):
            why = f"must have the URL of its asset in the release, {release_url(doc['release'], pin)}"
        else:
            why = _url_problem(pin["url"])
        if why:
            raise BlobError(f"{path.name}: the blob {sha} {why}")
        pins[sha] = pin
    return pins


def release_url(release, pin):
    """The URL of a pin's asset: in the pin's own release `tag` when it names one, else in `release["tag"]`."""
    return RELEASE_URL.format(repository=release["repository"], tag=pin.get("tag", release["tag"]), name=pin["name"])


def release_usage(path=None):
    """{"assets", "bytes", "releases": {tag: {"assets", "bytes"}}} of the files pinned in suite/blobs.json (or `path`).

    Read from the pins alone, with no network: every pinned file is one asset of its release.
    """
    path = pathlib.Path(path or BLOBS_FILE)
    load_pins(path)  # the same checks as any reader
    doc = json.loads(path.read_bytes())
    releases = {}
    for p in doc["blobs"]:
        r = releases.setdefault(p.get("tag", doc["release"]["tag"]), {"assets": 0, "bytes": 0})
        r["assets"] += 1
        r["bytes"] += p["size"]
    return {"assets": sum(r["assets"] for r in releases.values()), "bytes": sum(r["bytes"] for r in releases.values()),
            "releases": dict(sorted(releases.items()))}


def usage_warnings(usage):
    """A warning for each release at WARN_ASSETS assets or more, and one if the pins come to WARN_BYTES or more."""
    out = [f"the release {tag!r} holds {r['assets']} pinned assets, at or over {WARN_ASSETS} of GitHub's 1,000 per "
           "release: pin new files with a \"tag\" of a new release" for tag, r in usage["releases"].items()
           if r["assets"] >= WARN_ASSETS]
    if usage["bytes"] >= WARN_BYTES:
        out.append(f"the pinned files come to {usage['bytes']:,} bytes, at or over {WARN_BYTES:,}: time to decide on a "
                   "budget and a second copy (issue #484)")
    return out


def _report_usage(pins_path):
    usage = release_usage(pins_path)
    print(f"{usage['assets']} pinned asset(s), {usage['bytes']:,} bytes, in "
          + ", ".join(f"{tag} ({r['assets']}, {r['bytes']:,} bytes)" for tag, r in usage["releases"].items()))
    for w in usage_warnings(usage):
        print(f"::warning::{w}")


def _url_problem(url):
    """None if `url` is on an allowed scheme and host, else why not."""
    parts = urllib.parse.urlsplit(url)
    if parts.scheme not in ALLOWED_SCHEMES:
        return f"has a URL with scheme {parts.scheme!r}; only {sorted(ALLOWED_SCHEMES)} are fetched"
    if (parts.hostname or "") not in ALLOWED_HOSTS or parts.username or parts.password:
        return f"has a URL on host {parts.hostname!r}; only {sorted(ALLOWED_HOSTS)} are fetched"
    return None


def pin(sha256, pins=None, *, role=None):
    """The pin of `sha256`, or BlobError if suite/blobs.json does not list it (with that role, if given)."""
    if not isinstance(sha256, str) or not SHA256_RE.fullmatch(sha256):
        raise BlobError(f"{sha256!r} is not a SHA-256 (64 lowercase hexadecimal digits)")
    pins = load_pins() if pins is None else pins
    found = pins.get(sha256)
    if found is None:
        raise BlobError(f"the blob {sha256} is not pinned in suite/blobs.json")
    if role is not None and found["role"] != role:
        raise BlobError(f"the blob {sha256} is pinned as {found['role']!r}, not {role!r}")
    return found


def _sha256_of(path):
    """The SHA-256 of a regular file, from the in-process memo when the file has not changed since it was hashed."""
    st = os.stat(path, follow_symlinks=False)
    key = (str(path), st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)
    if key not in _HASHED:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            while chunk := f.read(CHUNK):
                h.update(chunk)
        _HASHED[key] = h.hexdigest()
    return _HASHED[key]


def _cached(path, entry):
    """True if `path` holds the pinned file, False if it is absent. A wrong file in the cache raises."""
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        return False
    if not os.path.isfile(path) or os.path.islink(path):
        raise BlobError(f"{path} is not a regular file; remove it and fetch the blob again")
    if st.st_size != entry["size"] or _sha256_of(path) != entry["sha256"]:
        raise BlobError(f"{path} does not match its pin (size {st.st_size}, pinned {entry['size']}); "
                        "remove it and fetch the blob again")
    return True


class _CheckedRedirects(urllib.request.HTTPRedirectHandler):
    """Follow a redirect only to an allowed scheme and host."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        why = _url_problem(newurl)
        if why:
            raise BlobError(f"the download of {req.full_url} redirects to a URL that {why}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _how_to_fetch(entry, path):
    return (f"Fetch it with `python verify/blobs.py fetch {entry['sha256']}` while online, or download {entry['url']} "
            f"to {path} (set {CACHE_ENV} to use another cache directory).")


def _download(entry, path):
    """Stream the pinned URL into `path`'s directory and rename it into place once it matches the pin."""
    why = _url_problem(entry["url"])
    if why:
        raise BlobError(f"the blob {entry['sha256']} {why}")
    if os.environ.get(OFFLINE_ENV):
        raise BlobError(f"the blob {entry['name']} ({entry['size']:,} bytes) is not in the cache at {path}, and "
                        f"{OFFLINE_ENV} is set, so it is not downloaded. " + _how_to_fetch(entry, path))
    path.parent.mkdir(parents=True, exist_ok=True)
    opener = urllib.request.build_opener(_CheckedRedirects)
    request = urllib.request.Request(entry["url"], headers={"User-Agent": "synthesis-challenge-blobs"})
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{entry['sha256'][:16]}.", suffix=".part")
    try:
        h, total = hashlib.sha256(), 0
        with os.fdopen(fd, "wb") as out, opener.open(request, timeout=TIMEOUT_SECONDS) as resp:
            length = resp.headers.get("Content-Length")
            if length is not None and length.isdigit() and int(length) > entry["size"]:
                raise BlobError(f"{entry['url']} serves {int(length):,} bytes, over the pinned {entry['size']:,}")
            while chunk := resp.read(CHUNK):
                total += len(chunk)
                if total > entry["size"]:
                    raise BlobError(f"{entry['url']} serves more than the pinned {entry['size']:,} bytes; refused")
                h.update(chunk)
                out.write(chunk)
        if total != entry["size"]:
            raise BlobError(f"{entry['url']} served {total:,} bytes, not the pinned {entry['size']:,}")
        if h.hexdigest() != entry["sha256"]:
            raise BlobError(f"{entry['url']} served a file whose SHA-256 is {h.hexdigest()}, not the pinned "
                            f"{entry['sha256']}; refused")
        os.chmod(tmp, 0o444)
        os.replace(tmp, path)
    except (urllib.error.URLError, socket.timeout, ConnectionError, OSError) as e:
        if isinstance(e, urllib.error.HTTPError):
            detail = f"HTTP {e.code} {e.reason}"
        else:
            detail = getattr(e, "reason", None) or e
        raise BlobError(f"the blob {entry['name']} ({entry['size']:,} bytes) is not in the cache at {path}, and "
                        f"{entry['url']} could not be downloaded ({detail}). " + _how_to_fetch(entry, path)) from None
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def fetch(sha256, pins=None, *, role=None, cache=None):
    """A local path to the pinned file `sha256`, from the cache or downloaded into it. BlobError if it cannot be had."""
    entry = pin(sha256, pins, role=role)
    path = pathlib.Path(cache or cache_dir()) / entry["name"]
    if not _cached(path, entry):
        _download(entry, path)
        if not _cached(path, entry):  # renamed in, then changed or removed under us
            raise BlobError(f"{path} vanished or changed right after it was fetched")
    return path


def read_bytes(sha256, pins=None, *, role=None, cache=None):
    """The bytes of the pinned file, checked against its SHA-256 as they are read."""
    entry = pin(sha256, pins, role=role)
    data = fetch(sha256, pins, role=role, cache=cache).read_bytes()
    if len(data) != entry["size"] or hashlib.sha256(data).hexdigest() != sha256:
        raise BlobError(f"the cached copy of {sha256} changed while it was read")
    return data


def _npz_arrays(path):
    """{name: array} of an .npz, read without pickle after checking its members and unpacked size."""
    import numpy as np  # only here, so that the rest of this module needs the standard library alone

    try:
        with zipfile.ZipFile(path) as z:
            infos = z.infolist()
    except zipfile.BadZipFile as e:
        raise BlobError(f"{path.name} is not an .npz archive ({e})") from None
    names = [i.filename for i in infos]
    if not names or any(not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}\.npy", n) for n in names):
        raise BlobError(f"{path.name} must hold only .npy arrays with plain names, not {names[:5]}")
    unpacked = sum(i.file_size for i in infos)
    if unpacked > MAX_UNPACKED_BYTES:
        raise BlobError(f"{path.name} unpacks to {unpacked:,} bytes, over the {MAX_UNPACKED_BYTES:,}-byte cap")
    try:
        with np.load(path, allow_pickle=False) as z:
            arrays = {name: z[name] for name in z.files}
    except ValueError as e:  # an object array needs pickle, which is refused
        raise BlobError(f"{path.name} cannot be read without pickle ({e})") from None
    for name, a in arrays.items():
        if a.dtype.hasobject:
            raise BlobError(f"{path.name}: array {name} holds Python objects")
        a.setflags(write=False)
    return arrays


def load(sha256, pins=None, *, role=None, cache=None):
    """The content of a pinned file by its format: {name: read-only array} for npz, the object for json, bytes for
    text."""
    entry = pin(sha256, pins, role=role)
    if entry["format"] == "npz":
        return _npz_arrays(fetch(sha256, pins, role=role, cache=cache))
    data = read_bytes(sha256, pins, role=role, cache=cache)
    if entry["format"] == "json":
        try:
            return json.loads(data.decode("utf-8"))
        except ValueError as e:
            raise BlobError(f"{entry['name']} is not valid JSON ({e})") from None
    return data


def check_all(pins=None):
    """Download every pinned file afresh, into a throwaway directory, and check it. A list of failures."""
    pins = load_pins() if pins is None else pins
    failures = []
    with tempfile.TemporaryDirectory(prefix="blobs-check-") as tmp:
        for sha in sorted(pins):
            try:
                fetch(sha, pins, cache=tmp)
                print(f"ok    {pins[sha]['name']} ({pins[sha]['size']:,} bytes) from {pins[sha]['url']}", flush=True)
            except BlobError as e:
                failures.append(f"{sha}: {e}")
                print(f"FAIL  {sha}: {e}", flush=True)
    return failures


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=("list", "fetch", "check"))
    ap.add_argument("sha256", nargs="*")
    ap.add_argument("--pins", default=None, help="the pin file (default suite/blobs.json)")
    args = ap.parse_args(argv)
    try:
        pins = load_pins(args.pins)
        if args.command == "list":
            for sha, entry in sorted(pins.items()):
                where = pathlib.Path(cache_dir()) / entry["name"]
                print(f"{sha}  {entry['size']:>12,}  {entry['format']:<5} {entry['role']:<9} "
                      f"{'cached' if where.is_file() else 'not cached'}  {entry['description']}")
            _report_usage(args.pins)
            return 0
        if args.command == "fetch":
            for sha in args.sha256 or sorted(pins):
                print(fetch(sha, pins))
            return 0
        failures = check_all(pins)
        print(f"{len(pins) - len(failures)} of {len(pins)} pinned blob(s) fetched and matched their pins")
        _report_usage(args.pins)
        return 1 if failures else 0
    except BlobError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
