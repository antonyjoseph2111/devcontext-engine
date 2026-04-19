# Security Policy

DevContext Engine is local-first and stores memory in a local SQLite database by default.

## Supported Versions

The latest `main` branch receives fixes.

## Reporting A Vulnerability

Please report security issues privately to the maintainer through GitHub before opening a public issue.

Include:

- affected version or commit
- reproduction steps
- expected impact
- suggested fix if available

## Security Notes

- Do not commit `.devcontext/` memory databases.
- Treat ingested project memory as potentially sensitive.
- Review generated onboarding briefs before sharing them publicly.
- Add authentication before deploying the API on a shared network.
