# Contributing to Windy Private Cloud

Thanks for your interest! 🎉

## How to contribute
1. Fork the repo and clone your fork.
2. Create a virtual environment and install dependencies:
   ```bash
   py -3 -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```
3. Create a branch: `git checkout -b feature/my-change`
4. Make your changes following the existing code style (PEP 8, type hints where reasonable, no inline comments unless necessary).
5. Run the test suite before opening a PR:
   ```bash
   .venv\Scripts\python.exe tests\smoke_test.py
   ```
6. Commit with a clear message and open a Pull Request against `main`.

## Reporting bugs
Use the GitHub Issue templates. For security issues, see SECURITY.md (do NOT open a public issue).

## Code style
- Python 3.12+, Flask conventions already in use.
- Keep secrets in `.env` (copy from `.env.example`); never commit `.env`.
