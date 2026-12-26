# Governance

EOW Library Builder is a small, maintainer-led open-source project.

## Roles

- **Maintainer (BDFL):** StefanThePro ([@StefanYasin](https://github.com/StefanYasin)) has final
  responsibility for releases, security response, roadmap, and merges.
- **Contributors:** anyone who opens an issue, reviews a change, improves documentation or
  translations, or submits a pull request. Contributors are listed automatically in release notes
  and GitHub's contributor graph.

## Decision making

- Routine fixes and documentation changes: lazy consensus through pull-request review.
- User-visible features, new content sources, packaging changes, and dependency additions:
  maintainer approval after CI passes.
- Security-sensitive changes: private coordination through GitHub Security Advisories; details are
  published after a fix is available.

## Releases

- Releases follow [Semantic Versioning 2.0.0](https://semver.org/). Breaking API/UI changes bump the
  major version; backwards-compatible features bump the minor version; fixes bump the patch version.
- Every release has an entry in [CHANGELOG.md](CHANGELOG.md) (Keep a Changelog format), a signed
  container image with provenance/SBOM attestations, and hash-published TOS packages.
- Tags use the `vX.Y.Z` form and are created only after CI is green on `main`.

## Becoming a maintainer

Sustained, constructive contributions (code, docs, translations, or community support) may lead to
an invitation as co-maintainer. There are no fees, corporate sponsors, or paid tiers.

## Code of Conduct and security

All participants are expected to follow [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md). Security reports
follow [SECURITY.md](SECURITY.md).
