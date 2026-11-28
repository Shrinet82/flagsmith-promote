#!/usr/bin/env python3
"""Subtitle lines for every narration clip: our script's exact words, timed by AWS Transcribe.

  python3 video/capture/make_captions.py <dir with Transcribe JSON per clip>

Transcribe gives each spoken word a start and end time but its own spelling ("2021" for "twenty
twenty-one", "Flagsmith, promote" for "flagsmith-promote"). The two letter streams are aligned, so
each script word takes the times of the spoken words its letters matched; a word with no match is
placed between its neighbours. Words are grouped into lines of at most 42 characters, breaking at
sentence ends. Writes video/public/captions.json: {clip: [{text, startMs, endMs}]}.
"""
import difflib
import json
import re
import sys
from pathlib import Path

VIDEO = Path(__file__).resolve().parent.parent
MAX = 42
# How a line should read on screen when the narration script spells it for the voice.
SHOW = [("Git Hub", "GitHub"), ("twenty twenty-one", "2021"), ("five forty-two", "#542"), ("forty-three lines", "43 lines"),
        ("Forty-two headless", "42 headless"), ("twenty-one out of twenty-one", "21 out of 21"), ("Seventy-three percent", "73%"),
        ("three tool calls instead of seventeen", "3 tool calls instead of 17"), ("seven scenarios", "7 scenarios"),
        ("applies seven changes", "applies 7 changes")]


def letters(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def align(script, items):
    words = script.split()
    spoken = [(i["alternatives"][0]["content"], float(i["start_time"]), float(i["end_time"])) for i in items if i["type"] == "pronunciation"]
    a, a_owner = "", []
    for wi, w in enumerate(words):
        for ch in letters(w):
            a += ch
            a_owner.append(wi)
    b, b_owner = "", []
    for si, (w, _, _) in enumerate(spoken):
        for ch in letters(w):
            b += ch
            b_owner.append(si)
    times = [None] * len(words)
    for blk in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for k in range(blk.size):
            wi, si = a_owner[blk.a + k], b_owner[blk.b + k]
            s, e = spoken[si][1], spoken[si][2]
            times[wi] = (min(times[wi][0], s), max(times[wi][1], e)) if times[wi] else (s, e)
    known = [i for i, t in enumerate(times) if t]
    for i, t in enumerate(times):  # place unmatched words between their neighbours
        if t is None:
            prev = max((k for k in known if k < i), default=None)
            nxt = min((k for k in known if k > i), default=None)
            s = times[prev][1] if prev is not None else 0.0
            e = times[nxt][0] if nxt is not None else s + 0.4
            times[i] = (s, max(e, s + 0.1))
    return list(zip(words, times))


def lines(timed):
    out, cur = [], []
    for w, t in timed:
        if cur and len(" ".join(x for x, _ in cur + [(w, t)])) > MAX:
            comma = max((i for i, (x, _) in enumerate(cur[:-1]) if x.endswith(",") and i >= 2), default=None)
            if comma is not None:  # break after the last comma, not mid-phrase
                out.append(cur[: comma + 1])
                cur = cur[comma + 1:]
            else:
                out.append(cur)
                cur = []
        cur.append((w, t))
        if w.endswith((".", "?", ":")) and len(" ".join(x for x, _ in cur)) > 12:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    res = []
    for i, ln in enumerate(out):
        start, end = ln[0][1][0], ln[-1][1][1] + 0.25
        if i + 1 < len(out):
            end = min(end, out[i + 1][0][1][0])
        res.append({"text": " ".join(w for w, _ in ln), "startMs": round(start * 1000), "endMs": round(end * 1000)})
    return res


def main():
    tx = Path(sys.argv[1])
    vo = json.loads((VIDEO / "vo.json").read_text())
    caps = {}
    for key, script in vo.items():
        for said, shown in SHOW:
            script = script.replace(said, shown)
        items = json.loads((tx / f"{key}.json").read_text())["results"]["items"]
        caps[key] = lines(align(script, items))
    (VIDEO / "public/captions.json").write_text(json.dumps(caps, indent=1))
    print({k: len(v) for k, v in caps.items()})


if __name__ == "__main__":
    main()
