# About this build

This documentation was built on **2026-12-23 19:09 UTC** from commit 7f86e42 on branch main, for **songleaf 0.0.48** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.0.48) is behind the latest release on PyPI (0.0.49): `pip install songleaf` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 7f86e42755b66b2101a250733c85b404a1e529d3 |
| Branch              | main                                     |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/thorwhalen/songleaf   |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | thorwhalen/songleaf                                                           |
| Run          | 51414782345                                                                   |
| Ref          | refs/heads/main                                                               |
| Event commit | 7f86e42755b66b2101a250733c85b404a1e529d3 (in the history of the built commit) |

## Tools

|          |         |
|----------|---------|
| epythet  | 0.2.32  |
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

Latest release: 0.0.49, newer than the documented version (0.0.48).

## Reproduce

```bash
git clone https://github.com/thorwhalen/songleaf && cd songleaf
git checkout 7f86e42755b66b2101a250733c85b404a1e529d3
pip install "epythet==0.2.32"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
