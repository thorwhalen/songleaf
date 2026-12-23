# About this build

This documentation was built on **2026-12-23 10:07 UTC** from commit b3a4c3b on branch main, for **songleaf 0.0.44** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.0.44) is behind the latest release on PyPI (0.0.45): `pip install songleaf` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | b3a4c3b0535a2cf977f2345cebbe344485bbc331 |
| Branch              | main                                     |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/thorwhalen/songleaf   |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | thorwhalen/songleaf                                                           |
| Run          | 51305012786                                                                   |
| Ref          | refs/heads/main                                                               |
| Event commit | b3a4c3b0535a2cf977f2345cebbe344485bbc331 (in the history of the built commit) |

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

Latest release: 0.0.45, newer than the documented version (0.0.44).

## Reproduce

```bash
git clone https://github.com/thorwhalen/songleaf && cd songleaf
git checkout b3a4c3b0535a2cf977f2345cebbe344485bbc331
pip install "epythet==0.2.26"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
