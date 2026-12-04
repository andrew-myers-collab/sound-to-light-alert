import contextlib
import io
import json
import os
import tempfile
import unittest
import wave
from unittest import mock

from soundlight import cli, synth
from soundlight.expected import EXPECTED
from tests import common


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = cli.main(list(args))
        except SystemExit as e:
            code = e.code
    return code, out.getvalue(), err.getvalue()


class CliTests(unittest.TestCase):
    def test_expected_table_for_11_files(self):
        self.assertEqual(len(EXPECTED), 11)
        for name, want in EXPECTED.items():
            got = [e["kind"] for e in sorted(common.all_events(name), key=lambda e: e["t_s"])
                   if e["kind"] in ("doorbell", "cry")]
            self.assertEqual(got, want, name)

    def test_exit_codes(self):
        d = tempfile.mkdtemp()
        out = os.path.join(d, "t.json")
        learn = [common.path("learn_%d.wav" % i) for i in (1, 2, 3)]
        self.assertEqual(run("learn", *learn, "-o", out)[0], 0)
        self.assertTrue(os.path.exists(out))
        self.assertEqual(run("learn", learn[0], common.path("cry.wav"), "-o", out)[0], 1)   # LRN002
        self.assertEqual(run("learn", learn[0], "-o", out)[0], 2)                            # one file
        self.assertEqual(run("learn", learn[0], os.path.join(d, "missing.wav"), "-o", out)[0], 2)
        tpl = common.path("bell_template.json")
        self.assertEqual(run("listen", common.path("other_chime.wav"), "--template", tpl)[0], 0)
        self.assertEqual(run("listen", common.path("bell.wav"), "--template", tpl)[0], 1)
        self.assertEqual(run("listen", os.path.join(d, "missing.wav"))[0], 2)
        self.assertEqual(run("listen", common.path("bell.wav"), "--template", os.path.join(d, "no.json"))[0], 2)
        self.assertEqual(run("listen", common.path("bell.wav"), "--format", "xml")[0], 2)
        with mock.patch.dict(cli.EXPECTED, {"bell.wav": []}):
            self.assertEqual(run("demo")[0], 1)                                              # mismatch

    def test_demo_prints_11_ok(self):
        old = os.getcwd()
        os.chdir(tempfile.mkdtemp())
        try:
            code, out, _ = run("demo")
        finally:
            os.chdir(old)
        self.assertEqual(code, 0)
        lines = out.strip().splitlines()
        self.assertTrue(lines[0].startswith("template front: 3 recordings, duration "))
        self.assertIn("bell.wav  DOORBELL  expected DOORBELL  OK", lines)
        self.assertEqual(lines[-1], "11 file(s): 11 OK, 0 mismatch")

    def test_wav_rate_error(self):
        d = tempfile.mkdtemp()
        bad = os.path.join(d, "rate8k.wav")
        with wave.open(bad, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(8000)
            w.writeframes(b"\x00\x00" * 8000)
        code, _, err = run("listen", bad)
        self.assertEqual(code, 2)
        self.assertIn("16000", err)

    def test_json_keys(self):
        code, out, _ = run("listen", common.path("bell.wav"), common.path("cry_short.wav"),
                           "--template", common.path("bell_template.json"), "--format", "json")
        self.assertEqual(code, 1)
        doc = json.loads(out)
        self.assertEqual(list(doc), ["files"])
        first, second = doc["files"]
        self.assertEqual(sorted(first), ["events", "file"])
        self.assertEqual(sorted(first["events"][0]), ["kind", "name", "score", "t_s"])
        self.assertEqual(first["events"][0]["kind"], "doorbell")
        self.assertEqual(first["events"][0]["name"], "front")
        self.assertEqual(second["events"], [])
        text = run("listen", common.path("bell.wav"), "--template", common.path("bell_template.json"))[1]
        self.assertRegex(text, r"bell\.wav: DOORBELL front at \d+\.\d\d s \(sim \d\.\d\d\)")

    def test_same_seed_same_files(self):
        a, b, c = tempfile.mkdtemp(), tempfile.mkdtemp(), tempfile.mkdtemp()
        for d, seed in ((a, 7), (b, 7), (c, 8)):
            synth.generate(d, seed)
        for name in ("bell.wav", "cry_short.wav", "speech_like.wav"):
            data = []
            for d in (a, b, c):
                with open(os.path.join(d, name), "rb") as f:
                    data.append(f.read())
            self.assertEqual(data[0], data[1])
            self.assertNotEqual(data[0], data[2])


if __name__ == "__main__":
    unittest.main()
