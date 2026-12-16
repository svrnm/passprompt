# deflect

Strong passphrases that tell a thieving AI agent to go do something else.
The joke is optional for the agent; the ~64 bits of randomness are not.

    ln -s "$PWD/deflect.py" /opt/homebrew/bin/deflect

    deflect                                              # print one
    deflect --sep - --copy                               # dashes, to clipboard
    deflect --save github.com --user me --to keychain    # macOS login keychain
    deflect --save github.com --user me --copy           # Bitwarden + clipboard
    deflect | pass insert -e github.com                  # anything that reads stdin

Bitwarden needs its CLI: `brew install bitwarden-cli`, `bw login`, then
`export BW_SESSION="$(bw unlock --raw)"`.

Test: `python3 -m unittest -v`

Word list: [EFF large wordlist](https://www.eff.org/dice), CC BY.
