# About this build

This documentation was built on **2026-12-23 10:11 UTC** from commit 8c3b39d on branch main, for **songleaf 0.0.46** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.0.46) is ahead of the latest release on PyPI (0.0.45): these docs describe unreleased code.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 8c3b39ddbb8b4b29f301f514dd4991d632658cef |
| Branch              | main                                     |
| Tags at this commit | 0.0.46                                   |
| Working tree        | clean                                    |
| Remote              | https://github.com/thorwhalen/songleaf   |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | thorwhalen/songleaf                                                           |
| Run          | 51305721770                                                                   |
| Ref          | refs/heads/main                                                               |
| Event commit | 940fefd6f48c1109a08f2ca24f38d4dd46649d64 (in the history of the built commit) |

## Tools

|          |         |
|----------|---------|
| epythet  | 0.2.26  |
| Sphinx   | 9.1.1   |
| docutils | 0.22.4  |
| Python   | 3.12.16 |

## Configuration as resolved

|               |                           |
|---------------|---------------------------|
| theme         | auto (Sphinx theme furo)  |
| accent        | #8e3c00                   |
| api_generator | autosummary               |
| ignore        | tests/, scrap/, examples/ |
| agent_outputs | true                      |
| aggregates    | md                        |
| ai_artifacts  | true                      |

## Package on PyPI

Latest release: 0.0.45, older than the documented version (0.0.46).

## Reproduce

```bash
git clone https://github.com/thorwhalen/songleaf && cd songleaf
git checkout 8c3b39ddbb8b4b29f301f514dd4991d632658cef
pip install "epythet==0.2.26"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
