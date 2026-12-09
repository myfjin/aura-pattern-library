# checks/ — ForgeProof checks for library patterns

Each `<lane>/.../<stem>.check.json` here is a ForgeProof check for the pattern at the same path
without the `checks/` prefix (`<lane>/.../<stem>.py`). A check records the pattern's entry-point
calls and their results, so another implementation of the same functions can be replayed against
them: `forgeproof check run <your_file.py> <stem>.check.json`.

What a check here has passed before it was ingested:

- **Proof.** Mutants of the reference pattern were run against the pattern's own self-test and
  against the check. The check kills at least 95% of the in-scope mutants the self-test kills,
  and each kills at least 3. The record is in the check's `proof` field.
- **Control.** The unmutated reference passes its own check, from the stored file, in a fresh
  process, on two machines (macOS with Python 3.11 and Linux with Python 3.10).
- **Specificity.** Independent implementations written only from the pattern's card pass the
  check, and none of its stated conventions conflicts with the card.
- **Scope.** At ingest the functions the check's replay enters are traced again on this tree and
  must equal the stored `proof.scope`.

What `library_verify.py` checks on every run (section (l)): the `checks/` signature; that every
check names an existing pattern; that its `pattern_sha256` equals that pattern's sha256 today;
that its content matches the digest its proof was computed on; and that its proof is accepted
with a PASS control. It prints a census line, `N checks / M patterns`. A pattern without a check
is not an error: most patterns have none yet.

A PASS means "matches the verified reference on the recorded calls". It is not a proof of
correctness. The limits are not a field of the check file: `forgeproof check run --json` reports
them in its `limits` field, including the reference's stated conventions. A check replays only
calls to the top-level functions named in its `proof.scope.in_scope`. Class methods are not
recorded as calls: a method is exercised only when one of those functions calls it, and
`proof.scope.out_of_scope` does not list methods.

Checks are added only by `tools/ingest_checks.py`, which signs this subtree. Never edit a check
by hand: its digest and the signature both go RED.
