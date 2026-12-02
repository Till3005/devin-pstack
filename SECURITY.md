# Security policy

## Reporting a vulnerability

Do not open a public issue. Report vulnerabilities through [GitHub private vulnerability reporting](https://github.com/Till3005/devin-pstack/security/advisories/new).

## Scope

devin-pstack is a set of Markdown skills and helper scripts that run inside Devin sessions under your own credentials. The riskiest surface is local: `scripts/install_local.sh` writes symlinks into Devin's scan paths and `scripts/local_schedule.py` installs launchd jobs. Review a script before running it, and report any script that touches files outside its documented paths.
