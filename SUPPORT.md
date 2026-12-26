# Support

EOW Library Builder is free, self-hosted, volunteer-maintained software provided as-is under the
MIT license.

## Where to get help

- **Setup & usage questions:** open a GitHub Discussion or an issue using the bug report template.
- **Bug reports:** https://github.com/StefanYasin/eow-library-builder/issues
- **Security vulnerabilities:** report privately via
  https://github.com/StefanYasin/eow-library-builder/security/advisories/new
- **TerraMaster app listing:** community review is handled by the TerraMaster App Center team.

## Before opening an issue

1. Check the [README](README.md) and [docs/](docs/).
2. Confirm the container is running and `GET /health` returns `{"ok": true, ...}`.
3. Look at the latest log in the dashboard Live Log panel (or `EOW-Library/_logs/`).
4. Include your version (`v1.2.0`), install method, and the exact error text with secrets redacted.

## Supported versions

Only the latest minor release receives fixes. See [SECURITY.md](SECURITY.md) for the support table.

## Scope

This project automates downloading openly licensed and public-domain content from upstream
projects. We cannot provide legal advice about redistribution in your jurisdiction, nor support for
third-party upstream sources when they are offline or change their URLs. Please report broken
upstream URLs as issues; catalog fixes are welcome.
