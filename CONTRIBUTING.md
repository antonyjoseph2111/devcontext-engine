# Contributing

Thanks for improving DevContext Engine.

## Local Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

## Checks

Run these before opening a pull request:

```powershell
python -m unittest discover -s tests -v
python -m compileall devcontext tests
```

## Development Notes

- Keep runtime memory out of git. The `.devcontext/` folder is ignored.
- Prefer parser and store changes with focused tests.
- Avoid changing public API response shapes without updating `docs/API.md`.
- Keep the local-first path working before adding external services.

## Good First Improvements

- Add more parser coverage.
- Improve relationship extraction.
- Add Chroma and Neo4j adapters behind interfaces.
- Add a screenshot or short demo video to the README.
