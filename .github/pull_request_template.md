## Summary

What does this PR change, and why?

## Checklist

- [ ] `python -m ruff check .` passes
- [ ] `python -m pytest --cov=app --cov=scripts --cov=tools --cov=packaging --cov-fail-under=80` passes
- [ ] `python packaging/build_package.py` and the aarch64 variant still validate
- [ ] `shellcheck -x scripts/*.sh` passes (or shell files were not touched)
- [ ] No secrets, tokens, or personal paths were added
- [ ] Docs/changelog updated for user-visible changes
- [ ] Any new content source is public domain, openly licensed, or explicitly free to redistribute
