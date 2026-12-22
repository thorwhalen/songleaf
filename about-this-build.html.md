# About this build

This documentation was built on **2026-12-22 04:56 UTC** from commit 478a2ae on branch main, for **songleaf 0.0.41** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.0.41) is behind the latest release on PyPI (0.0.42): `pip install songleaf` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 478a2ae90624ef7d3c81acbb31dd7aaa2b374cac |
| Branch              | main                                     |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/thorwhalen/songleaf   |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | thorwhalen/songleaf                                                           |
| Run          | 50976045976                                                                   |
| Ref          | refs/heads/main                                                               |
| Event commit | 478a2ae90624ef7d3c81acbb31dd7aaa2b374cac (in the history of the built commit) |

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

Latest release: 0.0.42, newer than the documented version (0.0.41).

## Reproduce

```bash
git clone https://github.com/thorwhalen/songleaf && cd songleaf
git checkout 478a2ae90624ef7d3c81acbb31dd7aaa2b374cac
pip install "epythet==0.2.26"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
