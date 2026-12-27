"""The works an entry builds on: `provenance.references` in submission.json.

Each item is one of

- an arXiv id, written `arXiv:2209.03478` (a version suffix such as `v2` and the old form
  `arXiv:quant-ph/0505030` are accepted), linked to arxiv.org;
- a DOI, written `doi:10.1073/pnas.1801723115`, linked to doi.org;
- a key of the repository's `refs.bib`, such as `childs2018toward`, linked to the board's References page.

The envelope schema (schemas/submission.schema.json) checks the shape of every item. `problem` adds what the schema
cannot: no final newline (which the schema's `$` lets through), no item listed twice, at most MAX_ITEMS of them, and every bare key
present in refs.bib. check_authorship.py runs it on every entry a pull request adds, and the site refuses to build
an entry page with a key refs.bib lacks, so an unknown key is never shown as if it were a citation.
Standard library only.
"""

import os
import re
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARXIV = re.compile(r"arXiv:(?P<id>(?:[0-9]{4}\.[0-9]{4,5}|[a-z-]+(?:\.[A-Z]{2})?/[0-9]{7})(?:v[0-9]+)?)")
DOI = re.compile(r"doi:(?P<id>10\.[0-9]{4,9}/[-._;()/:A-Za-z0-9]+)")
KEY = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,63}")
MAX_ITEMS = 32
_BIB_ENTRY = re.compile(r"@\w+\s*\{\s*([^,\s]+)\s*,")


def bib_keys(root=ROOT):
    """The set of entry keys in refs.bib at `root`; empty if it cannot be read."""
    try:
        with open(os.path.join(root, "refs.bib"), encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return set()
    return set(_BIB_ENTRY.findall(text))


def kind(ref):
    """("arxiv", id), ("doi", id) or ("bib", key) for a well-formed item, else None."""
    if not isinstance(ref, str):
        return None
    for name, pattern in (("arxiv", ARXIV), ("doi", DOI), ("bib", KEY)):
        m = pattern.fullmatch(ref)
        if m:
            return name, m.groupdict().get("id", ref)
    return None


def problem(refs, keys):
    """Why a `provenance.references` value is refused, or None. `keys` is the set of refs.bib keys."""
    if not isinstance(refs, list) or not refs:
        return ("provenance.references must be a non-empty list of arXiv ids (arXiv:2209.03478), DOIs "
                "(doi:10.1073/pnas.1801723115) or refs.bib keys")
    if len(refs) > MAX_ITEMS:
        return f"provenance.references lists {len(refs)} items; at most {MAX_ITEMS}"
    seen = set()
    for ref in refs:
        k = kind(ref)
        if k is None:
            return (f"provenance.references: {ref!r} is not an arXiv id (arXiv:2209.03478), a DOI "
                    "(doi:10.1073/pnas.1801723115) or a refs.bib key")
        if ref.lower() in seen:
            return f"provenance.references lists {ref!r} twice"
        seen.add(ref.lower())
        if k[0] == "bib" and ref not in keys:
            return (f"provenance.references: {ref!r} is not a key of refs.bib; cite the work as arXiv:<id> or "
                    "doi:<DOI>, or add it to refs.bib in a separate pull request first")
    return None


def href(ref, rel=""):
    """The address an item links to. `rel` is the path from the page to the site root, for a refs.bib key."""
    k = kind(ref)
    if k is None:
        raise ValueError(f"{ref!r} is not a reference")
    name, ident = k
    if name == "arxiv":
        return "https://arxiv.org/abs/" + ident
    if name == "doi":
        return "https://doi.org/" + urllib.parse.quote(ident, safe="/:;()._-")
    return rel + "references.html#" + urllib.parse.quote(ident, safe="-._~")
