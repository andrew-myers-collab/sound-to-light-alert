import ast
import os
import re
import unittest

from tests.common import ROOT

CORE = ["fft", "features", "doorbell", "cry", "lights", "config", "engine"]
BANNED = {"socket", "wifi", "socketpool", "_bleio", "urllib", "http"}
CLAIMS = ["baby monitor", "monitors your baby", "certified", "compliant", "approved",
          "guaranteed", "never misses"]
WARNING = ("> **WARNING:** This is a hobby aid. It is not a baby monitor and not a smoke or CO "
           "alarm. It can miss a sound or flash for the wrong sound. Never leave a child without "
           "the care you would give without it. Keep listed smoke and CO alarms, with visible or "
           "tactile signals where needed.")


def imports(path):
    with open(path, encoding="utf-8") as f:
        tree = ast.parse(f.read())
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                yield a.name
        elif isinstance(node, ast.ImportFrom):
            yield ("." * node.level) + (node.module or "")


def python_files():
    for folder in ("soundlight", "firmware", "tests"):
        for base, _, files in os.walk(os.path.join(ROOT, folder)):
            for f in files:
                if f.endswith(".py"):
                    yield os.path.join(base, f)


class PortabilityTests(unittest.TestCase):
    def test_core_imports_only_math(self):
        # Sibling imports from the package itself are allowed; every outside import must be math.
        for name in CORE:
            for imp in imports(os.path.join(ROOT, "soundlight", name + ".py")):
                self.assertIn(imp, ("math", "soundlight"), "%s imports %s" % (name, imp))

    def test_prv001_no_network_imports(self):
        for path in python_files():
            for imp in imports(path):
                self.assertNotIn(imp.split(".")[0], BANNED, "%s imports %s" % (path, imp))

    def test_firmware_compiles(self):
        path = os.path.join(ROOT, "firmware", "code.py")
        with open(path, encoding="utf-8") as f:
            compile(f.read(), path, "exec")

    def test_readme_starts_with_warning_and_makes_no_claim(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            text = f.read()
        norm = re.sub(r"\s+", " ", text).strip()
        self.assertTrue(norm.startswith(WARNING), norm[:80])
        rest = norm[len(WARNING):].lower()
        for phrase in CLAIMS:
            self.assertNotIn(phrase, rest, phrase)


if __name__ == "__main__":
    unittest.main()
