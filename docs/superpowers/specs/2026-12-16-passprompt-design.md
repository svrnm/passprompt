# passprompt: passphrases that are also prompt injections

**Status:** approved 2026-12-16

**Changed since:** testing showed that instructions and dotted phrases do nothing, while
plain sentences that lie about the password work. `passprompt` now generates those
(see `experiment/README.md`); the default separator is a space.

**Intent:** a dumb fun project. An AI agent that steals a password reads a
deflecting prompt. Not a defense; the password must still be strong on its own.

**Design**
- One stdlib-only Python script, `passprompt`, plus the bundled EFF large wordlist (7,776 words).
- Templates with random word slots. Every template has >= 5 slots filled by
  `secrets.choice` (>= 64 bits with script and wordlist known).
- `--sep` (default `.`), `--copy` (pbcopy), `--max-length` (fails instead of weakening).
- `--save SITE --user NAME --to bitwarden|keychain`. Secrets go via stdin, never argv.
- Bitwarden uses the official `bw` CLI, installed and unlocked by the user.
- Keychain uses the built-in `security` CLI.
- Other managers: pipe stdout, e.g. `passprompt | pass insert -e github.com`.

**Approaches considered**
- CLI script (picked): tiny, works with any manager.
- Browser extension: button on signup forms, far more work.
- Bitwarden fork: true integration, permanent maintenance.

**Non-goals:** guaranteed deflection, GUI, per-manager plugins beyond the two above.
