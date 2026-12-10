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
that its content matches the digest its proof was computed on; that its proof is accepted with a
PASS control; and that the table of class methods in this file is exactly what
`tools/unrecorded_methods.py` writes for this tree. It prints a census line, `N checks / M patterns`. A pattern without a check
is not an error: most patterns have none yet.

A PASS means "matches the verified reference on the recorded calls". It is not a proof of
correctness. The limits are not a field of the check file: `forgeproof check run --json` reports
them in its `limits` field, including the reference's stated conventions. A check replays only
calls to the top-level functions named in its `proof.scope.in_scope`. Class methods are not
recorded as calls: a method is exercised only when one of those functions calls it, and
`proof.scope.out_of_scope` does not list methods.
The methods left out are listed under [Class methods the checks do not record](#class-methods-the-checks-do-not-record).

Checks are added only by `tools/ingest_checks.py`, which signs this subtree. Never edit a check
by hand: its digest and the signature both go RED.

## Class methods the checks do not record

<!-- BEGIN GENERATED TABLE: written by tools/unrecorded_methods.py, do not edit by hand -->

These methods are defined in the top-level classes of the checked patterns. No check records a
call to any of them, so a check can pass an implementation in which one of them is wrong. A method
can still run during a replay, when a function that the check does call uses it; the table does
not show which methods do.

Special methods have names like `__init__`; every other method is listed as ordinary. Where the
only entry is the `__init__` of an error class, such as `AuraInputError(ValueError)`, the unrecorded
method is the one that builds that error. Inherited methods and methods added by a decorator
are not listed. A check that is not in the table has a pattern that defines no such methods.

- Checks: 21
- Checks whose pattern defines class methods: 7
- Of those, checks whose pattern defines ordinary methods: 1 (ordinary methods in total: 9)

| Pattern (links to its check) | Ordinary methods, not recorded | Special methods, not recorded |
|---|---|---|
| [`python/data-science/bayesian_iii_modeling_and_selection/bic_selects_true_degree.py`](python/data-science/bayesian_iii_modeling_and_selection/bic_selects_true_degree.check.json) | none | `AuraInputError(ValueError)`: `__init__` |
| [`python/data-science/bayesian_iii_modeling_and_selection/gp_regression_marginal_likelihood.py`](python/data-science/bayesian_iii_modeling_and_selection/gp_regression_marginal_likelihood.check.json) | none | `AuraInputError(ValueError)`: `__init__` |
| [`python/data-science/causal_inference_ii/heterogeneous_effects_subgroups.py`](python/data-science/causal_inference_ii/heterogeneous_effects_subgroups.check.json) | none | `AuraInputError(ValueError)`: `__init__` |
| [`python/data-science/econometrics_and_finance/black_scholes_monte_carlo.py`](python/data-science/econometrics_and_finance/black_scholes_monte_carlo.check.json) | none | `AuraInputError(ValueError)`: `__init__` |
| [`python/data-science/information_theory_and_probability/conjugate_priors.py`](python/data-science/information_theory_and_probability/conjugate_priors.check.json) | none | `AuraInputError(ValueError)`: `__init__` (defined 2 times) |
| [`python/data-science/statistical_modeling/em_two_coins.py`](python/data-science/statistical_modeling/em_two_coins.check.json) | none | `AuraInputError(ValueError)`: `__init__` |
| [`python/programming/monitoring/time_series_db.py`](python/programming/monitoring/time_series_db.check.json) | `TimeSeries`: `insert`, `query_range`, `aggregate`, `downsample`; `Series`: `insert`, `query_range`, `aggregate`, `downsample`, `get_series_names` | `Point`: `__post_init__`; `TimeSeries`: `__init__`, `__len__`, `__iter__`; `Series`: `__init__` |

<!-- END GENERATED TABLE -->

The `time_series_db` check covers only its four aggregation helper functions: `avg_func`, `max_func`,
`min_func` and `sum_func`. None of the nine ordinary methods listed for it runs during its replay, so
the check does not see a fault in them.
