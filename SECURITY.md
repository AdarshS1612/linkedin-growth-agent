# Security

## Reporting a vulnerability

Please **don't open a public issue** for security problems. Report them privately through
GitHub: **Security → Report a vulnerability** on this repository. You'll get a reply within a week.

## How the app is meant to run

- The dashboard holds your LinkedIn token. It listens on `127.0.0.1` only, rejects requests whose
  `Host` isn't `localhost` (DNS rebinding) and requires an `X-LG` header on writes (cross-site
  requests). **Don't expose it to the internet** or run it on a shared server.
- Secrets live in `.env` and `data/` (both git-ignored). Never commit them.
- The agent has no tool to publish, approve, connect or message. Publishing requires an approved
  post. Keep it that way: it also limits what a prompt injection in collected posts or imported
  CSVs could do.

Issues in that model (for example, a way for fetched content to trigger publishing, or a bypass of
the local-only checks) are exactly what we want to hear about.
