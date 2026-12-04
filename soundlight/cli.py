"""Command line: learn, listen, generate, demo."""
import argparse
import json
import os
import sys

from soundlight import config as C
from soundlight import doorbell, engine, synth, wavio
from soundlight.expected import EXPECTED


class Usage(Exception):
    pass


def analyze(samples, templates=()):
    """Run the engine over a whole recording. Return all event dicts."""
    lis = engine.Listener(templates)
    events = []
    for i in range(0, len(samples) - C.HOP + 1, C.HOP):
        events += lis.feed(samples[i:i + C.HOP])
    events += lis.finish()
    return events


def load_template(path):
    try:
        with open(path, encoding="utf-8") as f:
            return doorbell.Template.from_dict(json.load(f))
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise wavio.WavError("template %s: %s" % (path, e))


def learn_template(paths, name):
    """Return (template, reason). The reason is set when the template is refused."""
    recs = []
    for p in paths:
        sounds = [e for e in analyze(wavio.read(p)) if e["kind"] == "sound"]
        if sounds:
            big = max(sounds, key=lambda e: e["dur_s"])
            recs.append((big["vec"], big["dur_s"]))
        else:
            recs.append(None)
    return doorbell.learn(recs, name)


def events_of(path, templates):
    """Doorbell and cry events of one file, in time order."""
    ev = [e for e in analyze(wavio.read(path), templates) if e["kind"] in ("doorbell", "cry")]
    return sorted(ev, key=lambda e: e["t_s"])


def format_text(path, events):
    if not events:
        return "%s: no event" % path
    parts = []
    for e in events:
        if e["kind"] == "doorbell":
            parts.append("DOORBELL %s at %.2f s (sim %.2f)" % (e["name"], e["t_s"], e["score"]))
        else:
            parts.append("CRY at %.2f s" % e["t_s"])
    return "%s: %s" % (path, "; ".join(parts))


def cmd_learn(a):
    if not 2 <= len(a.wav) <= 5:
        raise Usage("learn needs 2 to 5 recordings")
    tpl, reason = learn_template(a.wav, a.name)
    if tpl is None:
        print(reason, file=sys.stderr)
        return 1
    with open(a.output, "w", encoding="utf-8") as f:
        json.dump(tpl.to_dict(), f)
    print("wrote %s: template %s, %d recordings, duration %.2f to %.2f s"
          % (a.output, tpl.name, tpl.n, tpl.dur_min_s, tpl.dur_max_s))
    return 0


def cmd_listen(a):
    templates = [load_template(p) for p in a.template]
    results = [(p, events_of(p, templates)) for p in a.wav]
    if a.format == "json":
        doc = {"files": [{"file": p, "events": [
            {"t_s": round(e["t_s"], 2), "kind": e["kind"], "name": e["name"],
             "score": round(e["score"], 3)} for e in ev]} for p, ev in results]}
        text = json.dumps(doc, indent=2)
    else:
        text = "\n".join(format_text(p, ev) for p, ev in results)
    if a.output:
        with open(a.output, "w", encoding="utf-8") as f:
            f.write(text + "\n")
    else:
        print(text)
    return 1 if any(ev for _, ev in results) else 0


def make_set(folder, seed):
    """Write the sample files and bell_template.json. Return the template."""
    synth.generate(folder, seed)
    tpl, reason = learn_template([os.path.join(folder, n) for n in synth.LEARN_FILES], "front")
    if tpl is None:
        raise Usage("synthetic learn files were refused: " + reason)
    with open(os.path.join(folder, "bell_template.json"), "w", encoding="utf-8") as f:
        json.dump(tpl.to_dict(), f)
    return tpl


def cmd_generate(a):
    make_set(a.dir, a.seed)
    print("wrote %d WAV files and bell_template.json to %s"
          % (len(synth.LEARN_FILES) + len(synth.TEST_FILES), a.dir))
    return 0


def label(kinds):
    return " ".join(k.upper() for k in kinds) if kinds else "no event"


def cmd_demo(a):
    folder = "demo-out"
    tpl = make_set(folder, 1)
    print("template %s: %d recordings, duration %.2f to %.2f s"
          % (tpl.name, tpl.n, tpl.dur_min_s, tpl.dur_max_s))
    bad = 0
    for name in synth.TEST_FILES:
        got = [e["kind"] for e in events_of(os.path.join(folder, name), [tpl])]
        ok = got == EXPECTED[name]
        bad += 0 if ok else 1
        print("%s  %s  expected %s  %s" % (name, label(got), label(EXPECTED[name]),
                                          "OK" if ok else "MISMATCH"))
    n = len(synth.TEST_FILES)
    print("%d file(s): %d OK, %d mismatch" % (n, n - bad, bad))
    return 1 if bad else 0


def parser():
    p = argparse.ArgumentParser(prog="soundlight", description="Doorbell and cry sound to light alert.")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("learn", help="build a doorbell template from 2 to 5 recordings")
    s.add_argument("wav", nargs="+")
    s.add_argument("-o", "--output", required=True)
    s.add_argument("--name", default="front")
    s = sub.add_parser("listen", help="detect doorbell and cry events")
    s.add_argument("wav", nargs="+")
    s.add_argument("--template", action="append", default=[])
    s.add_argument("--format", choices=["text", "json"], default="text")
    s.add_argument("-o", "--output")
    s = sub.add_parser("generate", help="write the synthetic sample files")
    s.add_argument("dir")
    s.add_argument("--seed", type=int, default=1)
    sub.add_parser("demo", help="generate, listen to every file and compare with the expected result")
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    cmds = {"learn": cmd_learn, "listen": cmd_listen, "generate": cmd_generate, "demo": cmd_demo}
    try:
        return cmds[args.cmd](args)
    except (Usage, wavio.WavError) as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
