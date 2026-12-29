# SEEN: Sequential Exposure Encoding for Lossless Software Log Compression

Anonymous package for the paper of the same title. It holds the codec, its tests, the replay and analysis programs, and every measurement table that the paper uses.

SEEN tries several predictions for each numeric log field. A comparison is *exposed* while its outcome is open given the candidates and the past replies of the scan. Only exposed comparisons are coded, and only they update a predictor's test history. Candidates advance after every value. The test order is optimal for a stated pilot cost over all 64 sets of earlier predictors.

## Two commands

```bash
bash check.sh
```

builds the codec with the installed Zstandard, LZ4, liblzma, and zlib and runs every offline check. It verifies the digests of the frozen sources, tests that unsafe paths are refused, compares the order search with enumeration, reproduces the demonstration of Figures 1 and 2 and the probabilities of Table 2, and runs byte-exact round trips. It then regenerates 15 logs of the simulation and restores each from four archives. With the library versions of the measurements, the archive sizes must also equal the stored ones. `bash check.sh --all` covers all 45 logs. Any failed step ends the script with an error.

```bash
bash reproduce.sh "$HOME/seen-paper"
```

recomputes the reported numbers from the stored measurements and regenerates the measured tables and the sources of the data figures. The output directory must be new or empty. Add `--pdf` to compile the figures.

See `REPRODUCE.md` for libraries, paths, and the full experiment.

## Contents

| Path | Purpose |
|---|---|
| `code/bench` | Frozen codec, frame reader, measurement driver, tests |
| `code/bench/variants/hazard.hpp` | The method. `Matches` is the candidate memory, `Context` a test history, `Search` the set counts and order, `occurrences` the scan, `fit` the choice of a route |
| `code/worked_example.cpp` | Demonstration of the test-list routine for Figures 1 and 2 |
| `code/history_model.cpp` | Probabilities of Table 2 |
| `code/intervention.*`, `code/census.*` | Fixed-archive replays and exposure accounting |
| `code/risk_sim.py` | Simulation |
| `code/tasks.py` and other scripts | Data preparation, reference replays, full experiment |
| `checks` | Programs used by `check.sh` |
| `protocols` | Input checksums, record ranges, published reference values, upstream pins, source digests, analysis plan |
| `results` | Measurement tables without log content |
| `paper` | Scripts, editable figure sources, table bodies, and the list of reported numbers |

## Names in the code

| Code | Paper |
|---|---|
| `pulse`, `natural`, `nooffer`, `minimal`, `matched` | SEEN, fixed order, no test list, no event coding, direct XZ |
| `zero`, `history`, `subset`, `t0_pulse`, `noids`, `nocross` | One counter; Hold, Layout, and Lag 2 only; list that may omit predictors; times left in the text; layout ranks as bytes; no contexts from earlier channels |
| `repeat`, `impute`, `natural` in route tables | Test aliases again, count every skip as a failure, use the fixed order |
| `mask`, `archive` columns | Range-coded replies before XZ, complete archive after XZ |
| Hold, Label, Other, Conditional, Alternate, Shift | Hold, Layout, Anchor, Key, Lag 2, Shift |
| `LN`, `LNP` | LogNexus with one and four threads per block |
| `novel`, `stays`, `copies`, `interleaved`, `aliased` | new, hold, anchor, mixed, alias |

## Provenance

`protocols/ANALYSIS_PLAN.md` gives the role of every measurement set and names the reference measurements that are shared. Raw logs and restored files are not included. Third-party programs keep their own licenses, are credited in `protocols/upstream.csv`, and are fetched at pinned commits.
