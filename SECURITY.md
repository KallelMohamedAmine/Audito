# Security Policy

## Using Audito responsibly

Audito is a **defensive, read-only** pre-audit tool. Only run it against a repository you **own or
are explicitly authorised to audit**. Audito inspects code statically, never executes the target,
never modifies it, and proposes fixes for a human to review. Do not use it to attack systems you do
not control.

See [docs/security-and-trust.md](docs/security-and-trust.md) for the full threat model, privacy
guarantees and data handling.

## Reporting a vulnerability

If you find a security issue in Audito itself (not in a repository it audited), please report it
privately rather than opening a public issue:

- Open a GitHub **security advisory** on this repository (Security → Report a vulnerability), or
- contact the maintainers through the repository owner's listed contact.

Please include steps to reproduce and the affected version/commit. We aim to acknowledge reports
quickly and will credit reporters who wish to be named.

**Please do not** include working exploit code, real secrets, or data from a third party's systems
in a report. A description and a minimal reproduction are enough.

## Scope

In scope: the Audito code in this repository (CLI, discovery, privacy/redaction, graph, detectors,
intel, council, verifier, outputs).

Out of scope: vulnerabilities in a repository that Audito *audited* (those are the point of the
tool), and issues in third-party dependencies (report those upstream; we track advisories via
OSV.dev).

## Supported versions

This is a hackathon prototype. Security fixes target the latest `main`.
