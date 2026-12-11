# CueProof

**A small language for checking what a rehearsal change moved.**

Live shows are timed to the second. When a cue changes (the first sound cue runs two seconds long), stage managers rebuild the rehearsal cue sheet by hand, and the cues that hang off the changed one are the first to be missed. CueProof reads the original cue sheet and a change together, propagates the change through the cues that depend on it, and refuses the result if two cues on the same channel would now collide.

It does not run the show. It checks the sheet before anyone prints it.

Built for **Syntax Summit** (Devpost), December 2026. Python 3.10+, no dependencies.

## 30-second demo

```bash
python cueproof.py rehearsal.cue                     # base sheet: sound at 0, title at 10, sound at 15
python cueproof.py rehearsal.cue --compare long_intro # first sound +2s, so the two cues after it move +2s; the fixed credit does not
python cueproof.py rehearsal.cue --variant collision  # the +10s version pushes the title into the credit: rejected, with file line numbers
python -m unittest -v                                 # 12 tests
```

`tests.txt` and `demo.txt` are the recorded output of those runs.

## The grammar

One line is one statement. Blank lines and whole-line `#` comments are allowed.

| Statement | Meaning |
|---|---|
| `show "Title"` | One show name per file |
| `lane projection` | A rehearsal channel on which only one cue may be live at a time |
| `cue title on projection at 10 for 4` | starts at 10s, lasts 4s |
| `cue intro on sound after title + 1 for 6` | starts 1s after `title` ends |
| `variant short` / `cut intro` / `end` | a variant that removes a cue without touching the original |
| `variant delayed` / `delay title by 2` / `end` | a variant that moves a cue and everything that depends on it |

Rules: integer seconds 0–999999; duration at least 1; names are lowercase letters, digits and underscores, starting with a letter. Variants do not nest, and each variant changes exactly one cue. Re-anchoring is written by a person in the source. An interval is `[start, end)`, so cues may touch exactly.

Not supported on purpose: deliberate mixing inside one lane, timecode frames, real-time execution, a GUI.

## How it works

```
lines → parse → symbol check → dependency walk + cycle check → time assignment + lane collision check → JSON
```

Each cue is resolved once; sorting is O(n log n). Only the first collision is reported, with the line numbers of both cues, because that is the one a person has to fix first.

The output is plain JSON so another tool (a sheet generator, a diff, a rehearsal report) can consume it.

## What it is not

- Not a lighting or sound console; nothing is executed.
- Not a replacement for a cue sheet; it runs before the sheet is printed.
- No support for frame-accurate timecode, deliberate overlaps on one lane, or nested variants.

## AI disclosure

The design, code, tests and this README were produced with ChatGPT (GPT) assistance under the entrant's direction, and the test runs in `tests.txt` / `demo.txt` and the demo video are the real output of this code. The submission names this plainly rather than presenting the assistant's work as unaided.

## License

MIT.
