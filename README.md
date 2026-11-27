# AllSearch (working name)

A free search across PubMed, trial registries, regional databases and other open
sources, with results grouped by study. No Embase.

**Status: Phase 0 (access and benchmark). There is no search interface yet.**

Plan: [docs/plan.md](docs/plan.md)

## What exists

| File | Purpose |
|---|---|
| `data/sources.json` | Access route and rules for 43 sources; the only place these are recorded |
| `scripts/register.py` | Validates the register and renders [docs/source-register.md](docs/source-register.md) |
| `scripts/preflight.py` | Calls each source in `data/probes.json` once and records what answers |
| `reports/` | Dated preflight results |
| `scripts/benchmark.py` | Freezes and scores a development benchmark |
| `data/benchmark/` | 20 Cochrane intervention search strategies with their relevant PMIDs |
| `docs/permission-letters.md` | Draft letters to source owners (none sent) |

## Run

Python 3.11 or later. The scripts use the standard library; tests need pytest.

```
python scripts/preflight.py
python -m pytest -q tests
```

Rebuilding the benchmark needs a local clone of the source repository. It contains
file names that Windows cannot check out, so clone without a checkout:

```
git clone --no-checkout --depth 1 --filter=blob:none https://github.com/CLEF-TAR/tar.git data/external/clef-tar
python scripts/benchmark.py
```

## Limit of the benchmark

All 286 included-study PMIDs (and all 448 screened-in PMIDs) lie inside the original
MEDLINE search results. It can test whether our query translation reproduces those
searches. It cannot show what registries or regional databases add; that needs a
purpose-built set.

## Attribution

Benchmark data derive from [CLEF TAR](https://github.com/CLEF-TAR/tar), MIT licence.
