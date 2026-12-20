# Flatdir — Copilot instructions

## Project

Flatdir is a lightweight Python library and CLI
that generates flat JSON indexes of files and
directories.

It supports local directories, remote directory
listings, filtering, metadata and custom plugins.

## Development principles

- Support Python 3.10 and later.
- Prefer the Python standard library.
- Keep runtime dependencies to a minimum.
- Preserve backward compatibility.
- Preserve existing JSON output conventions.
- Keep the CLI simple and consistent.
- Avoid unrelated refactoring.

## Project structure

- src/flatdir/ contains the Python package.
- src/flatdir/plugins/ contains field plugins.
- tests/ contains automated tests.
- docs/ contains documentation.

## Testing

Install the development environment using:

    python -m pip install -e .
    python -m pip install --group tests

Run tests using:

    python -m pytest

Run coverage using:

    python -m coverage run
    python -m coverage report

## Changes

- Add regression tests for bug fixes.
- Add tests for new CLI options.
- Use temporary directories in filesystem tests.
- Mock remote HTTP requests in unit tests.
- Update documentation for public API changes.
- Keep pull requests focused.

## Restrictions

- Never publish to PyPI automatically.
- Never change the package version unless requested.
- Never introduce breaking changes without approval.
- Never execute untrusted plugin files externally
  supplied by users.
- Never expose credentials or secrets.

## Pull requests

Include:
- Summary of changes.
- Motivation.
- Tests performed.
- Compatibility considerations.
- Documentation changes.
