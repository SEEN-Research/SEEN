# Reproduction

## Offline check

Install the libraries with their headers. On Ubuntu 24.04:

```bash
sudo apt-get install g++ python3 libzstd-dev liblz4-dev liblzma-dev zlib1g-dev
```

```bash
bash check.sh
```

GCC 13 and Clang 18 or later work. Libraries in other places are named by the usual variables:

```bash
CXX=clang++ CPPFLAGS="-I/opt/include" LDFLAGS="-L/opt/lib -Wl,-rpath,/opt/lib" bash check.sh
```

`LDLIBS` replaces `-lzstd -llz4 -llzma -lz` when the libraries have other names. The script stops with a message if a library or header is missing. Byte restoration of the generated logs is a test with every library version. Their archive sizes were measured with Zstandard 1.5.5 and XZ 5.4.5, the versions of Ubuntu 24.04. With these two versions every size must equal the stored one exactly. With others the script prints the comparison for information, because a library may choose a different encoding of the same data.

## Numbers, tables, and figures

```bash
python3 -m pip install numpy
```

```bash
bash reproduce.sh "$HOME/seen-paper" --pdf
```

The figures use Times New Roman, found by family name. If the font is in a folder that TeX does not search, add `--font-dir` with that folder. The output directory must be new or empty and lie outside the package. Any other path is refused before the first write. Without `--pdf` no TeX installation is needed.

| Output | Produced by | Input |
|---|---|---|
| Statements in the text | `paper/scripts/recompute.py`, `check_numbers.py` | `results`, `protocols` |
| Tables 3 to 7 | `paper/scripts/make_tables.py` | `results`, `protocols/published_rq1.csv` |
| Figures 3 to 6 | `paper/scripts/make_figures.py` | `results` |
| Figures 1 and 2 | `paper/figures/src/example.tex`, `codec.tex` | values printed by `code/worked_example.cpp` |
| Table 2 | `code/history_model.cpp`, `paper/scripts/history_model.py` | generated tests |

`code/worked_example.cpp` applies the test-list routine directly to a supplied channel of eight values, with three of the six predictors. It prints the trace, the search, and the acceptance probability and ideal cost of every reply (`checks/worked_example.expected.txt`). The automatic choice of a route is `fit` in `code/bench/variants/hazard.hpp`. It offers the test list to channels with at least 64 pilot values and an estimate of at least 32 bytes, and it runs in the round trips, the generated logs, and the full experiment.

## Full experiment

The measured host ran Ubuntu 24.04, GCC 13.3, Python 3.11, GNU tar 1.35, XZ 5.4.5, and Zstandard 1.5.5 on an AMD EPYC 7K62 (`protocols/upstream/environment.json`). The reference programs need further libraries:

```bash
sudo apt-get install libpcre2-dev libarchive-dev libboost-iostreams1.83-dev time tar xz-utils zstd gzip
```

Choose a dedicated work directory with several hundred GiB of free space, and an isolated Python environment. The directory must be new or empty and may neither lie inside this package nor contain it:

```bash
export WORK="$HOME/seen-work"
```

```bash
mkdir -p "$WORK" && python3.11 -m venv "$HOME/seen-venv" && . "$HOME/seen-venv/bin/activate" && pip install -r requirements.txt
```

```bash
python code/setup_work.py "$WORK" --all-controls
```

The last command creates the layout of `$WORK` and fetches the 31 pinned third-party source files. Every file is compared with its recorded digest before anything is compiled. The command can be repeated on its own work directory and then only verifies. It refuses other occupied directories, and directories of the layout that are links. Offline, pass `--mirror DIR`, where `DIR` holds the subfolders `lognexus`, `denum`, and `loglite` at the commits listed in `protocols/upstream.csv`. Data can also be placed by hand: the Loghub archives named in `protocols/inputs.csv` go to `$WORK/inputs/loghub-archives/`, and `liberty2.gz` goes to `$WORK/inputs/comparison-sources/`.

Select four distinct physical cores with `lscpu -e=CPU,CORE,SOCKET`, then run the stages:

```bash
python code/tasks.py "$WORK" build selftest baselines download extract --cores 0-3
```

```bash
python code/tasks.py "$WORK" reference --cores 0-3 --parallel 0-15
```

```bash
python code/tasks.py "$WORK" primary other-systems sample timing transfer ablate aligned mechanism fixed-routes --cores 0-3
```

| Stage | Work | Needs |
|---|---|---|
| `build`, `selftest` | Build the codec, run its unit and round-trip tests | setup |
| `baselines` | Build LogNexus, Denum, and LogLite | setup with `--all-controls` |
| `download`, `extract` | Fetch the Loghub archives, assemble and verify the 16 sources, cut the windows of the paired runs | `download` needs the network |
| `verify-inputs` | Compare the assembled sources with `protocols/inputs.csv` again | `extract` |
| `reference` | LogNexus on complete files, with token and line audits | `baselines`, `extract` |
| `primary` | SEEN on complete files and the comparison report | `build`, `reference` |
| `other-systems` | General compressors and Denum on complete files, LogLite on central blocks | `build`, `baselines`, `extract` |
| `sample` | Codec variants on the central blocks | `build`, `extract` |
| `timing` | Paired runs and the joined Hadoop file | `build`, `baselines`, `extract` |
| `transfer` | Liberty windows, both systems and the controls | `build`, `baselines`, network or a local `liberty2.gz` |
| `ablate`, `aligned` | Refitted controls on complete files, then their comparison | `primary` |
| `mechanism` | Simulation and exposure accounting | `primary` |
| `fixed-routes` | Replays of the archives with one changed rule | `primary`, `transfer`, `mechanism` |

`download` and `verify-inputs` can be repeated. The other stages write their outputs once and stop if these exist.

Inputs are the 16 complete Loghub sources (https://doi.org/10.5281/zenodo.8196385) and the Liberty log of the USENIX Computer Failure Data Repository (https://www.usenix.org/cfdr-data). `protocols/inputs.csv` gives the digest, member order, and line count of each assembled source, and `protocols/LI_windows.csv` the record ranges of the 16 Liberty windows. The reference system is the LogNexus release at https://doi.org/10.5281/zenodo.21281836. Speeds depend on the host.
