#!/usr/bin/env python3
"""ingest_checks — copy proven ForgeProof checks into the signed `checks/` subtree.

    python tools/ingest_checks.py --set SET.tsv --forgeproof-src <forgeproof>/src \
        --python <interpreter for the pattern children> --scratch <dir> [--check-only]

SET.tsv: one check per line, `<source dir>\t<path under checks/>`; the source file is
`<source dir>/<path under checks/>` (e.g. `python/data-science/<shelf>/<stem>.check.json`).

First, the tree's own checks/ must be clean: its signature authentic and unaltered and every check
in it verifying (library_verify.checks_signature + check_problems). Otherwise the ingest is refused
before anything is written or signed, so a check altered since the last signing is never re-signed.

Every check in the set is examined BEFORE anything is written; one refusal refuses the whole set,
and each refusal names its check. A check is refused unless:
  - ForgeProof's own loader accepts it (format, version, proof record, digest);
  - library_verify.check_problem() finds nothing: it names an existing pattern, its
    pattern_sha256 equals that pattern's sha256 in THIS tree, its proof is accepted with a PASS
    control — the same helper the verifier runs, so ingest and verify cannot drift;
  - library_verify's digest equals ForgeProof's on it;
  - its proof was computed by the engine given here (engine_sha256), so the re-trace below is
    the proof's own scope rule and not another version's;
  - RE-TRACE: the functions the check's primary replay enters, traced on a byte-identical copy
    of the pattern in this tree (recorded calls plus every gate seed's perturbed calls, as the
    proof traced them), give exactly the stored `proof.scope` (in_scope, out_of_scope,
    in_scope_sites). The scope is outside the digest, so this is what catches a hand-edited
    `in_scope`;
  - its destination under checks/ does not exist yet (nothing is ever overwritten by name).

Then (not with --check-only) the checks are copied in, `checks/` is signed with the existing key
(its public key must equal this library's aura-signing.pub, or nothing is signed), and the
checks/ part of library_verify is run on the tree. rc 0 only when all of it is clean.
Run the full `library_verify.py` afterwards; commit the tree whole.
"""
from __future__ import annotations

import argparse
import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import library_verify as lv  # noqa: E402  (also resolves folder_nature, as the verifier does)
from folder_nature.mark import signing  # noqa: E402

TRADEMARK = "AURA Pattern Library"
SCOPE_FIELDS = ("in_scope", "out_of_scope", "in_scope_sites")


def load_forgeproof(src: Path):
    src = Path(src).resolve()
    if not (src / "forgeproof" / "checks" / "prove.py").is_file():
        raise SystemExit(f"--forgeproof-src {src}: no forgeproof/checks/prove.py under it")
    sys.path.insert(0, str(src))
    from forgeproof.checks import format as fmt, prove, replay  # noqa: E402
    return fmt, prove, replay


def read_set(path: Path) -> list:
    out = []
    for i, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) != 2:
            raise SystemExit(f"{path}:{i}: want '<source dir>\\t<path under checks/>'")
        out.append((Path(parts[0]), Path(parts[1])))
    rels = [r.as_posix() for _, r in out]
    dup = sorted({r for r in rels if rels.count(r) > 1})
    if dup:
        raise SystemExit(f"{path}: a check is listed twice: {', '.join(dup)}")
    if not out:
        raise SystemExit(f"{path}: the set is empty")
    return out


def retrace(fp, check: dict, pattern: Path, scratch: Path, k: int, *, python: str, timeout: float) -> str | None:
    """None when the re-traced scope equals the stored one; else why not."""
    fmt, prove, replay = fp
    src_bytes = pattern.read_bytes()
    src = src_bytes.decode("utf-8")
    root = scratch / f"c{k}"
    root.mkdir(parents=True)
    place = root / "m0"
    place.mkdir()
    placed = place / pattern.name
    placed.write_bytes(src_bytes)
    if placed.read_bytes() != src_bytes:
        return "the placed copy is not byte-identical to the pattern"
    kw = dict(python=python, memory_mb=2048, scratch_parent=root, keep_scratch=False)
    seeds = list(check["proof"].get("seeds") or fmt.GATE_SEEDS)
    preps = {}
    for s in seeds:
        preps[s] = replay.prepare_reference(check, placed, s, timeout=timeout, **kw)
        if preps[s].failure:
            return f"re-trace: seed {s}: {preps[s].failure}"
    sc = prove.trace_scope(placed, check, preps, seeds, python=python, timeout=timeout, memory_mb=2048,
                           scratch_parent=root, keep_scratch=False)
    defs = [d.name for d in prove.top_defs(ast.parse(src))]
    if sc.failure is None and sc.names != defs:
        sc.failure = f"the trace saw other top-level defs ({sc.names}) than the pattern ({defs})"
    if sc.failure:
        return f"re-trace: {sc.failure}"
    got = prove.scope_summary(src, prove.owned_sites(src), sc.entered)
    stored = check["proof"].get("scope") or {}
    diff = [f for f in SCOPE_FIELDS if got.get(f) != stored.get(f)]
    if diff:
        return ("stored scope differs from the re-trace on this tree: "
                + "; ".join(f"{f} stored {stored.get(f)!r}, traced {got.get(f)!r}" for f in diff))
    return None


def examine(fp, src_dir: Path, rel: Path, k: int, args) -> tuple[str | None, dict | None]:
    fmt, prove, _ = fp
    name = f"{lv.CHECKS_SUBTREE}/{rel.as_posix()}"
    if rel.is_absolute() or ".." in rel.parts:
        return f"{name}: the path under checks/ must be relative and inside it", None
    src = src_dir / rel
    try:
        check = fmt.load(src)                       # format, version, proof record, digest
    except (fmt.CheckFormatError, OSError) as e:
        return f"{name}: ForgeProof refuses it ({e})", None
    why = lv.check_problem(ROOT, rel, check)
    if why:
        return why, None
    if lv.check_digest(check) != fmt.check_digest(check):
        return f"{name}: library_verify's digest and ForgeProof's disagree on it", None
    eng = prove.engine_sha256()
    if check["proof"].get("engine_sha256") != eng:
        return (f"{name}: proved by engine {str(check['proof'].get('engine_sha256'))[:12]}, not by the "
                f"engine given ({eng[:12]}): the re-trace would not be the proof's scope rule"), None
    if (ROOT / lv.CHECKS_SUBTREE / rel).exists():
        return f"{name}: already in the library (never overwritten by name)", None
    pattern = ROOT / rel.parent / check["pattern"]["file"]
    why = retrace(fp, check, pattern, args.scratch, k, python=args.python, timeout=args.timeout)
    if why:
        return f"{name}: {why}", None
    return None, check


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--set", required=True, type=Path)
    ap.add_argument("--forgeproof-src", required=True, type=Path)
    ap.add_argument("--python", required=True, help="interpreter for the pattern children")
    ap.add_argument("--scratch", required=True, type=Path, help="a new directory for the re-trace")
    ap.add_argument("--timeout", type=float, default=120.0)
    ap.add_argument("--key", type=Path, default=Path.home() / ".config/folder-nature/aura-signing.key")
    ap.add_argument("--check-only", action="store_true", help="examine and re-trace; write nothing")
    args = ap.parse_args(argv)

    # KD-S4B-1: ingest re-signs checks/, so a check altered since its last signing would be signed
    # over silently. Refuse unless the checks/ already in this tree is authentic and every check
    # in it verifies -- before anything is written (not even --scratch) and before anything is signed.
    pub = (ROOT / "aura-signing.pub").read_text(encoding="utf-8").strip()
    before = lv.checks_signature(ROOT, pub) + lv.check_problems(ROOT)[0]
    if before:
        print(f"REFUSED — {lv.CHECKS_SUBTREE}/ in this tree is not clean before ingest "
              f"({len(before)} problem(s)); nothing was written:")
        for w in before:
            print(f"  - {w}")
        return 1

    if args.scratch.exists():
        print(f"REFUSED — --scratch {args.scratch} exists; give a new directory")
        return 2
    args.scratch.mkdir(parents=True)
    fp = load_forgeproof(args.forgeproof_src)
    entries = read_set(args.set)
    print(f"[ingest] {len(entries)} check(s); engine {fp[1].engine_sha256()[:12]}; tree {ROOT.name}")

    refused, ok = [], []
    for k, (src_dir, rel) in enumerate(entries):
        why, check = examine(fp, src_dir, rel, k, args)
        print(f"  {'ok     ' if not why else 'REFUSED'} {rel.as_posix()}" + (f" — {why}" if why else ""))
        (refused if why else ok).append(why or (src_dir, rel))
    if refused:
        print(f"REFUSED — {len(refused)} of {len(entries)} check(s); nothing was written:")
        for w in refused:
            print(f"  - {w}")
        return 1
    if args.check_only:
        print(f"CHECK-ONLY — {len(ok)} check(s) would be ingested; nothing was written")
        return 0

    seed = signing.read_private_key(args.key)
    if signing.ed.publickey(bytes.fromhex(seed)).hex() != pub:
        print("REFUSED — the signing key is not this library's key (aura-signing.pub); nothing was written")
        return 1
    croot = ROOT / lv.CHECKS_SUBTREE
    for src_dir, rel in ok:
        dest = croot / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        with open(dest, "xb") as f:                 # exclusive: never over a file by name
            f.write((src_dir / rel).read_bytes())
    signing.sign_directory(croot, TRADEMARK, seed)
    fails = lv.checks_signature(ROOT, pub)
    cfails, n = lv.check_problems(ROOT)
    fails += cfails
    n_pat = sum(len(v) for v in lv.shippable_files(ROOT).values())
    print(f"[ingest] copied {len(ok)}, signed {lv.CHECKS_SUBTREE}/; census {n} checks / {n_pat} patterns")
    if fails:
        print(f"RED — {len(fails)} problem(s):")
        for f in fails:
            print(f"  - {f}")
        return 1
    print("GREEN — checks/ is signed and every check verifies; now run library_verify.py on the whole tree")
    return 0


if __name__ == "__main__":
    sys.exit(main())
