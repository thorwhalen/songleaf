# About this build

This documentation was built on **2026-12-23 19:06 UTC** from commit 20ad5f6 on branch main, for **songleaf 0.0.47** (from pyproject.toml).

#### NOTE
Nothing suggests a mismatch: the tree was clean at the commit above, and the documented version is the one on PyPI.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 20ad5f619a3a75c64d16aaaf0299752b47ac0a16 |
| Branch              | main                                     |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/thorwhalen/songleaf   |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | thorwhalen/songleaf                                                           |
| Run          | 51414204416                                                                   |
| Ref          | refs/heads/main                                                               |
| Event commit | 20ad5f619a3a75c64d16aaaf0299752b47ac0a16 (in the history of the built commit) |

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

Latest release: 0.0.47, the same as the documented version.

## Reproduce

```bash
git clone https://github.com/thorwhalen/songleaf && cd songleaf
git checkout 20ad5f619a3a75c64d16aaaf0299752b47ac0a16
pip install "epythet==0.2.32"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
