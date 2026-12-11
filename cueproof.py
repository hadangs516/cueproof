"""CueProof v0.2: validate rehearsal cue sheets, never control equipment."""
import re, sys, json
from pathlib import Path

IDENT = r"[a-z][a-z0-9_]*"
RULES = [
    ("show", re.compile(r'show "([^"]+)"')),
    ("lane", re.compile(rf"lane ({IDENT})")),
    ("cue", re.compile(rf"cue ({IDENT}) on ({IDENT}) at ([0-9]{{1,6}}) for ([0-9]{{1,6}})")),
    ("after", re.compile(rf"cue ({IDENT}) on ({IDENT}) after ({IDENT}) \+ ([0-9]{{1,6}}) for ([0-9]{{1,6}})")),
    ("cut", re.compile(rf"cut ({IDENT})")),
    ("delay", re.compile(rf"delay ({IDENT}) by ([0-9]{{1,6}})")),
]
class Invalid(ValueError):
    pass

def check(source, variant=None):
    show = None
    lanes, cues, variants = set(), {}, {}
    section = None
    def fail(line, msg):
        raise Invalid(f"line {line}: {msg}")
    for ln, raw in enumerate(source.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if section is not None and line == "end":
            section = None
            continue
        if section is None and (m := re.fullmatch(rf"variant ({IDENT})", line)):
            section = m[1]
            if section in variants:
                fail(ln, "duplicate variant: " + section)
            variants[section] = {}
            continue
        for name, pattern in RULES:
            if m := pattern.fullmatch(line):
                break
        else:
            fail(ln, "unrecognized statement")
        a, *b = m.groups()
        if section is not None:
            actions = variants[section]
            if name not in ("cut", "delay"):
                fail(ln, "only cut/delay allowed inside variant")
            if a in actions:
                fail(ln, "duplicate variant edit: " + a)
            actions[a] = (name, int(b[0]) if b else 0, ln)
        elif name == "show":
            if show is not None:
                fail(ln, "only one show header allowed")
            show = a
        elif name == "lane":
            if a in lanes:
                fail(ln, "duplicate lane: " + a)
            lanes.add(a)
        elif name in ("cue", "after"):
            if a in cues:
                fail(ln, "duplicate cue: " + a)
            lane, *args = b
            parent, offset, duration = (None, *args) if name == "cue" else args
            if int(duration) < 1:
                fail(ln, "duration must be positive")
            cues[a] = (lane, parent, int(offset), int(duration), ln)
        else:
            fail(ln, "cut/delay require a variant")
    if section is not None:
        fail(len(source.splitlines()), "missing end")
    if not show or not cues:
        raise Invalid("show header and at least one cue required")
    if variant is not None and variant not in variants:
        raise Invalid("unknown variant: " + variant)
    for actions in variants.values():
        for cue, (_, _, ln) in actions.items():
            if cue not in cues:
                fail(ln, "unknown cue: " + cue)
    for cue, (lane, parent, _, _, ln) in cues.items():
        if lane not in lanes:
            fail(ln, "unknown lane: " + lane)
        if parent is not None and parent not in cues:
            fail(ln, "unknown anchor: " + parent)
    actions = variants.get(variant, {})
    placed = {}
    for origin in cues:
        if origin in placed or actions.get(origin, ("",))[0] == "cut":
            continue
        path, seen, curr = [], set(), origin
        while curr is not None and curr not in placed:
            if curr in seen:
                fail(cues[curr][-1], "anchor cycle: " + " -> ".join(path + [curr]))
            if actions.get(curr, ("",))[0] == "cut":
                fail(cues[path[-1]][-1], f"{path[-1]} still depends on cut cue {curr}; cut or re-anchor the dependent cue")
            path.append(curr)
            seen.add(curr)
            curr = cues[curr][1]
        for cue in reversed(path):
            lane, parent, offset, duration, ln = cues[cue]
            start = (placed[parent]["end"] if parent is not None else 0) + offset + actions.get(cue, ("", 0))[1]
            placed[cue] = dict(cue=cue, lane=lane, start=start, end=start + duration, line=ln)
    rows = sorted(placed.values(), key=lambda row:(row["start"], row["lane"], row["cue"]))
    if not rows:
        raise Invalid("variant removes every cue")
    latest = {}
    for row in rows:
        prev = latest.get(row["lane"])
        if prev and prev["end"] > row["start"]:
            overlap = min(prev["end"], row["end"]) - row["start"]
            fail(row["line"], f'{row["lane"]}: {prev["cue"]} (line {prev["line"]}) overlaps {row["cue"]} by {overlap}s')
        latest[row["lane"]] = row
    return dict(show=show, variant=variant or "base", duration=max(r["end"] for r in rows), cues=rows)

def main():
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file", type=Path)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--variant")
    mode.add_argument("--compare", metavar="VARIANT")
    args = p.parse_args()
    try:
        source = args.file.read_text(encoding="utf-8")
        if args.compare:
            before = check(source)
            after = check(source, args.compare)
            b = {r["cue"]: r for r in before["cues"]}
            a = {r["cue"]: r for r in after["cues"]}
            result = dict(variant=args.compare, duration_before=before["duration"], duration_after=after["duration"],
                          cut=sorted(b.keys() - a.keys()), moved=[dict(cue=k, before=b[k]["start"], after=a[k]["start"])
                            for k in sorted(a) if a[k]["start"] != b[k]["start"]])
        else:
            result = check(source, args.variant)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    except (Invalid, OSError, UnicodeError) as error:
        print(f"CueProof: {error}", file=sys.stderr)
        return 2
if __name__ == "__main__":
    sys.exit(main())
