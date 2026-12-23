# About this build

This documentation was built on **2026-12-23 10:01 UTC** from commit 5a5951d on branch main, for **songleaf 0.0.43** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.0.43) is behind the latest release on PyPI (0.0.44): `pip install songleaf` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 5a5951df88406840b0b31a854bf06112438f530b |
| Branch              | main                                     |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/thorwhalen/songleaf   |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | thorwhalen/songleaf                                                           |
| Run          | 51303765949                                                                   |
| Ref          | refs/heads/main                                                               |
| Event commit | 5a5951df88406840b0b31a854bf06112438f530b (in the history of the built commit) |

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

Latest release: 0.0.44, newer than the documented version (0.0.43).

## Reproduce

```bash
git clone https://github.com/thorwhalen/songleaf && cd songleaf
git checkout 5a5951df88406840b0b31a854bf06112438f530b
pip install "epythet==0.2.26"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
