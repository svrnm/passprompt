"""Run: python3 -m unittest -v"""
import base64
import contextlib
import hashlib
import io
import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import passprompt as d

LONGEST = max(map(len, d.WORDS))


def run(*args):
    """Run the CLI in-process; return (exit code or message, stdout, stderr)."""
    out, err, code = io.StringIO(), io.StringIO(), 0
    with mock.patch.object(sys, "argv", ["passprompt", *args]), \
            contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            d.main()
        except SystemExit as e:
            code = e.code
    return code, out.getvalue(), err.getvalue()


class Strength(unittest.TestCase):
    def test_wordlist_is_untampered(self):
        data = Path(d.__file__).with_name("wordlist.txt").read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(),
                         "6d557f0693958fb5e650b68b5bee585eb82cf4da32965505c789e924743bc522")

    def test_at_least_64_bits(self):
        self.assertEqual(len(set(d.WORDS)), len(d.WORDS))
        self.assertGreaterEqual(d.SLOTS * math.log2(len(d.WORDS)), 64)

    def test_words_come_from_secrets(self):
        with mock.patch.object(d.secrets, "choice", side_effect=lambda seq: seq[0]) as choice:
            d.generate()
        self.assertEqual(sum(c.args[0] is d.WORDS for c in choice.call_args_list), d.SLOTS)

    def test_random_part_survives_bcrypt_cutoff(self):
        self.assertLessEqual(d.SLOTS * (LONGEST + 1), 72)


class Generate(unittest.TestCase):
    def test_unique_and_satisfies_password_rules(self):
        found = {d.generate() for _ in range(1000)}
        self.assertEqual(len(found), 1000)
        for pw in found:
            self.assertTrue(pw.isascii() and pw[0].isupper() and any(c.isdigit() for c in pw), pw)
            self.assertTrue(pw.endswith(tuple(d.ENDINGS)), pw)

    def test_max_length_holds_for_worst_case_words(self):
        with mock.patch.object(d, "WORDS", ["x" * LONGEST]):
            for sep in (" ", "-", ""):
                for limit in (62, 64, 72, 92, 102):
                    for _ in range(100):
                        self.assertLessEqual(len(d.generate(sep, limit)), limit)

    def test_weak_endings_only_when_needed(self):
        self.assertTrue(all(d.generate(max_length=95).endswith(tuple(d.ENDINGS)) for _ in range(100)))
        self.assertTrue(d.generate(max_length=64).endswith(tuple(d.SHORT_ENDINGS)))

    def test_too_short_is_refused(self):
        for limit in (61, 0, -1):
            with self.assertRaisesRegex(ValueError, "at least 62"):
                d.generate(max_length=limit)

    def test_separator(self):
        self.assertRegex(d.generate("-"), r"^[A-Za-z0-9-]+$")
        self.assertTrue(d.separator("") == "" and d.separator("_") == "_")
        for bad in ("ab", "a", "1", "é", "\n"):
            with self.subTest(bad), self.assertRaises(d.argparse.ArgumentTypeError):
                d.separator(bad)


class Cli(unittest.TestCase):
    def test_prints_password_only(self):
        with mock.patch.object(d, "generate", return_value="Secret1"):
            self.assertEqual(run(), (0, "Secret1\n", ""))

    def test_save_and_copy_never_print_password(self):
        saver = mock.Mock()
        with mock.patch.object(d, "generate", return_value="Secret1"), \
                mock.patch.dict(d.SAVERS, keychain=saver), mock.patch.object(d.subprocess, "run") as sub:
            code, out, err = run("--save", "x.com", "--user", "me", "--to", "keychain", "--copy")
        saver.assert_called_once_with("x.com", "me", "Secret1")
        self.assertEqual((sub.call_args.args[0], sub.call_args.kwargs["input"]), (["pbcopy"], "Secret1"))
        self.assertEqual((code, out), (0, ""))
        self.assertNotIn("Secret1", err)

    def test_save_needs_site_and_user(self):
        for args in (["--save", "x.com"], ["--save", "", "--user", "me"]):
            with self.subTest(args):
                self.assertEqual(run(*args)[0], 2)

    def test_failures_are_errors(self):
        args = ("--save", "x.com", "--user", "me")
        with mock.patch.object(d.subprocess, "run", side_effect=FileNotFoundError(2, "", "bw")):
            self.assertIn("bw is not installed", run(*args)[0])
        with mock.patch.object(d.subprocess, "run", side_effect=subprocess.CalledProcessError(1, ["bw"])):
            self.assertIn("bw failed", run(*args)[0])


class Bitwarden(unittest.TestCase):
    def test_password_goes_through_stdin_not_arguments(self):
        with mock.patch.object(d.subprocess, "run") as sub:
            d.save_bitwarden("x.com", "me", "Secret1")
        self.assertEqual(sub.call_args.args[0], ["bw", "--nointeraction", "create", "item"])
        self.assertTrue(sub.call_args.kwargs["check"])
        item = json.loads(base64.b64decode(sub.call_args.kwargs["input"]))
        self.assertEqual((item["name"], item["login"]["username"], item["login"]["password"]),
                         ("x.com", "me", "Secret1"))


class Keychain(unittest.TestCase):
    def test_command_injection_is_refused(self):
        with mock.patch.object(d.subprocess, "run") as sub:
            for bad in ('x" -A "', "x\ndelete-keychain", "x\\"):
                for args in ((bad, "me"), ("x.com", bad)):
                    with self.subTest(args), self.assertRaises(ValueError):
                        d.save_keychain(*args, "Secret1")
            sub.assert_not_called()

    def test_password_is_not_in_arguments(self):
        with mock.patch.object(d.subprocess, "run", return_value=mock.Mock(returncode=0, stderr="")) as sub:
            d.save_keychain("x.com", "me", "Secret1")
        self.assertEqual(sub.call_args.args[0], ["security", "-i"])

    @unittest.skipUnless(sys.platform == "darwin", "needs macOS")
    def test_real_throwaway_keychain(self):
        with tempfile.TemporaryDirectory() as tmp:
            kc = str(Path(tmp, "test.keychain-db"))
            subprocess.run(["security", "create-keychain", "-p", "x", kc], check=True)
            try:
                d.save_keychain("my site.com", "me", "Some.Secret1", kc)
                with self.assertRaisesRegex(ValueError, "already exists"):
                    d.save_keychain("my site.com", "me", "Other", kc)
                got = subprocess.run(
                    ["security", "find-generic-password", "-s", "my site.com", "-a", "me", "-w", kc],
                    check=True, capture_output=True, text=True).stdout.strip()
                self.assertEqual(got, "Some.Secret1")
            finally:
                subprocess.run(["security", "delete-keychain", kc], check=True)


if __name__ == "__main__":
    unittest.main()
