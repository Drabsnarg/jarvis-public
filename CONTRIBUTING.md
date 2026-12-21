# Contributing to Jarvis

Thanks for looking. Jarvis is a one-person project, so small, focused changes
are the easiest to review and merge.

## Before you start

- Open an issue first for anything bigger than a typo or a small fix, so we can
  agree on the approach before you write code.
- Jarvis targets Windows 11, Python 3.12 and Windows PowerShell 5.1. The
  [README](README.md#develop-and-test) explains how to run a development GUI
  and the tests.

## Layout

The repository uses numbered folders. Please keep to them and do not add `src/`,
`tests/` or `docs/` folders.

| Folder | What goes there |
|---|---|
| `10_DOCS` | Design notes and reference docs |
| `20_SRC` | Source code |
| `30_SCRIPTS` | PowerShell and helper scripts |
| `40_TESTS` | Tests |
| `50_HANDOFF`, `60_AUDIT` | Builder handoffs and audit reports |
| `70_LOGS` | Test and diagnostic output (ignored by Git) |

`CLAUDE.md` and `AGENTS.md` are the working rules for the AI builder and
auditor. They describe the maintainer's own setup, including drive letters,
and you do not need to follow those paths.

## Pull requests

- Keep each pull request to one change, with a clear description of what it
  does and how you tested it.
- Add or update tests in `40_TESTS` for any behaviour change, and run the
  affected tests before you open the pull request.
- Say what you ran and what you saw. Mark anything you could not test.
- Do not weaken a safety check, an approval step or a test to make something
  pass.

## Secrets and personal data

Never commit API keys, tokens, passwords, `.env` files, databases, logs or real
mail content. Jarvis keeps credentials in Windows Credential Manager. Use the
fake values in the existing test fixtures as a pattern for your own tests.

## Security issues

Please do not report a security problem in a public issue. Use the
**Report a vulnerability** button on the repository's Security tab instead.

## License

By contributing, you agree that your contribution is released under the
[MIT License](LICENSE) that covers this project.
