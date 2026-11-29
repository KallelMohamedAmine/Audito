# ADR 0001 — Do not obfuscate Audito's own code

- **Status:** Accepted (2026-11-29)
- **Deciders:** Swizzy (on the user's request), for the team
- **Context question:** "To protect against reverse engineering, should we obfuscate or compile
  Audito's source to make our code harder to understand?"

## Decision

**No.** We will not obfuscate, encrypt or compile Audito's source to hide its logic. We ship the
code readable. Effort goes instead to (a) hardening Audito against being *exploited* by a hostile
target, and (b) trust-building through transparency.

## Why

1. **It cannot actually work.** Barak et al. (2001) proved there is no general-purpose obfuscator
   that hides a program's behaviour ("virtual black-box"). For interpreted Python the bytecode
   ships with the program. Every tool (PyArmor, Cython, even Nuitka) only *raises an attacker's
   cost*; none makes the logic secret.
2. **It works against our main goal.** Audito reads customers' private source code. For that kind
   of tool, "you can read exactly what we do with your code" is the strongest trust lever we have.
   Obfuscating our own auditor would contradict the transparency we are selling.
3. **There is little secret to hide.** The 22 detectors encode the public ANCS Référentiel d'Audit
   v3.1; the pipeline design is know-how, not a hidden algorithm. Anyone can re-derive the rules.
4. **It has real present costs.** Obfuscation breaks readable stack traces and debugging, and it
   obstructs the hackathon jury, who must be able to read the repository.

## What we do instead

- **Harden against exploitation, not inspection.** The target is never executed or imported
  (`tests/test_no_execution.py`), secrets are redacted before anything leaves the raw-text stage
  (`tests/test_no_secret_leak.py`), and untrusted repo text is treated as data, not instructions
  (council prompt `shared.txt` rule 2).
- **Protect real IP server-side, if we ever commercialize.** The only genuinely
  non-reverse-engineerable option is code that never ships. If there is a paid tier, keep the core
  open and move the expensive-to-replicate parts (council prompts, a hosted KB, cross-file
  analysis) to a server — mirroring Semgrep's open-core / paid-Pro split. *(Planned, not now.)*

## Consequences

- The repository stays fully readable; no build step is added for "protection".
- If we later distribute a standalone binary for convenience, compiling with Nuitka is acceptable
  as *friction and packaging*, explicitly not as a security control.
- This decision is revisited only if Audito gains a genuinely secret algorithm that is not derivable
  from a public standard.

## References

- Barak et al., *On the (Im)possibility of Obfuscating Programs* (CRYPTO 2001 / JACM 2012).
- See `docs/security-and-trust.md` §4.2 (protecting Audito) and §6 (trust & go-to-market).
