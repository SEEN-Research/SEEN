# Analysis plan and evidence roles

The comparison rules were fixed before any evaluation on Loghub. The source is the unit of analysis.

1. **Primary panel.** 16 complete Loghub sources, blocks of 100,000 records, four concurrent blocks on four physical cores. Sources up to 192 MiB run three times, larger ones once. Medians per source.
2. **Measures.** Compression ratio, encoding speed, decoding speed. Every SEEN archive must restore its input byte for byte. LogNexus is checked with its own token verifier, and byte identity is recorded separately.
3. **Advancement rule.** At least 44 of the 48 cells above both the local LogNexus replay and the printed value plus 0.0005, higher means for all three measures, and a geometric mean ratio above 1. The rule describes the complete system and is not an inferential test.
4. **Prior exposure.** Loghub is public and was visible throughout. Six designs were evaluated on it up to the freeze of SEEN. SEEN was the sixth and the first to meet rule 3. The Holm family therefore has 6 x 3 = 18 sign tests. `results/family.csv` gives the rank and multiplier of the SEEN tests in this family.
5. **Paired runs.** 11 short sources and three interior windows of four blocks from each of the five long sources, 26 pairs. Both systems run in succession on the same cores after the input has been read. A seeded shuffle assigns the first position as evenly as the odd group sizes allow: LogNexus is first in 6 of 11 and in 8 of 15 pairs, SEEN in the other 12. A long source enters the summary with the median of its three ratios, so the geometric mean is taken over 16 sources. These pairs carry the speed conclusions. On the five long sources the complete LogNexus run overlapped in time with its 16-core variant (`paired_mode_overlap` in `results/reference_runs.csv`).
6. **Refitted controls.** Fixed order, no test list, no event coding on all sources. They ran in a later campaign, so their speeds are descriptive.
7. **Direct XZ, exposure accounting, and fixed-archive replays.** Specified after the primary result. Descriptive.
8. **Liberty.** Reserved until the design was fixed. 16 windows of one machine, one transfer case, no interval over windows.
9. **Generated logs (simulation).** 45 files from five regimes, three layout counts, and three seeds. No role in the comparison rule.
10. **Development.** 12 simulations, eight groups of LogChunks build logs, and two TraceBench partitions (`results/development.csv`).
11. **Shared reference measurements.** The complete-file replay of LogNexus and the runs of Denum, LogLite, and the general compressors were collected once and are shared with other studies on the same inputs. They are one set of observations. Repeating them in another study does not make them independent. The runs of SEEN and its controls, the paired runs, the Liberty pairs, and the fixed-archive replays were made for SEEN.
