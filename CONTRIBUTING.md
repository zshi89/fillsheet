# Contributing to fillsheet

Thank you for your interest in contributing to **fillsheet**!

## Design Principles

1. **Zero runtime dependencies**: Core functionality must stay on the Python 3.10+ standard library.
2. **100% offline & private**: Never add telemetry, analytics, or external CDN links to the CLI or generated HTML reports.
3. **Verifiable financial math**: Every new fee rule, matching edge case, or metric must come with clear unit tests.

## Local Setup

```bash
git clone https://github.com/zshi89/fillsheet.git
cd fillsheet
pip install -e ".[dev]"
pytest -v
ruff check src tests
```

## Great First Contributions

- Broker CSV adapters (e.g., Charles Schwab, Fidelity, Futu/Moomoo, Yuanta, Fubon, Sinopac, Cathay) with sanitized sample fixtures.
- Additional regional fee/tax presets (e.g., Japan, Hong Kong, UK stamp duty).
- Bug fixes and edge-case tests for corporate actions, splits, or multi-currency logs.

## Submitting a Pull Request

1. Fork the repository and create a topic branch (`git checkout -b feat/my-change`).
2. Add tests covering your changes and ensure `pytest` and `ruff check src tests` pass.
3. Open a pull request describing the motivation, behavior changes, and test coverage.
