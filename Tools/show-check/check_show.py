"""Read one local practice transcript. Python 3.11+, standard library only."""
import argparse
import json
import math
import re
from collections import defaultdict
from pathlib import Path

STOP = set("""about after again almost also always another back because before being better both could does doing down each either even ever everyone every first from going good have here into just know like little make maya more much must next never nobody number once only other over really robin said same second should some something still take that their them then there these they thing think third this those time today very want well were what when where which while will with would your chat story sorry tell three people right here that really someone let's""".split())


def read(path):
    rows = []
    with path.open(encoding="utf-8-sig") as f:
        for i, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                r = json.loads(line)
                for key in ("start", "end"):
                    v = r[key]
                    if type(v) not in (int, float) or not math.isfinite(v) or v < 0:
                        raise ValueError()
                if (r["end"] < r["start"] or r["speaker"] not in ("robin", "maya", "viewer")
                        or type(r["simulated"]) is not bool or not isinstance(r["name"], str)
                        or not isinstance(r["text"], str) or not r["text"].strip()):
                    raise ValueError()
            except (KeyError, TypeError, ValueError, OverflowError):
                raise ValueError(f"Invalid transcript row {i}. Check GUIDE.txt.") from None
            r["text"] = " ".join(r["text"].split())
            r["low"] = r["text"].casefold().replace("’", "'")
            r["words"] = re.findall(r"\w+", r["low"])
            r["topics"] = {(w[:-1] if w.endswith("s") and not w.endswith(("ss","us","is")) else w) for w in r["words"]
                           if len(w) >= 4 and w.isalpha() and w not in STOP}
            rows.append(r)
    return sorted(rows, key=lambda r: r["start"])


def stamp(t):
    mins, ms = divmod(round(t*1000), 60000)
    h, m = divmod(mins, 60)
    return f"{h:02}:{m:02}:{ms/1000:06.3f}"


def ref(r, text=None):
    t = text or r["text"]
    return stamp(r["start"]) + ' “' + (t if len(t) <= 66 else t[:65]+'…') + '”'


def intervals(rows):
    merged = []
    for r in rows:
        a, b = r["start"], r["end"]
        if not merged or a > merged[-1][1]:
            merged.append([a, b, r])
        elif b > merged[-1][1]:
            merged[-1][1:] = [b, r]
    return merged


def answered(q, replies):
    for r in replies:
        if r["start"]-q["start"] > 45:
            break
        name = q["name"].strip().casefold().lstrip("@")
        if (q["topics"] & r["topics"] or (name and name in r["words"])
                or re.match(r"^(yes|no|nope|yep|absolutely|maybe|sure)\b", r["low"])):
            return True
    return False


def report(rows):
    if not rows:
        return "Practice show | No entries.\n"
    host = [r for r in rows if r["speaker"] == "maya"]
    viewers = [r for r in rows if r["speaker"] == "viewer"]
    speech = [r for r in rows if r["speaker"] != "viewer"]
    span = max(r["end"] for r in rows)-rows[0]["start"]
    talk = sum(b-a for a, b, _ in intervals(host))
    ratio = f"{talk/span:.1%}" if span else "unknown share"
    lines = ["Practice show | Times are hh:mm:ss.sss",
             f"Maya spoke for {talk:.3f} s of {span:.3f} s ({ratio}), "
             f"{len(host)} lines, {sum(len(r['words']) for r in host)} words.",
             f"Viewer entries {len(viewers)} ({sum(r['simulated'] for r in viewers)} simulated).",
             "Up to three examples per group. Possible findings need a human check."]
    def section(label, items):
        lines.append(f"\n{label} ({len(items)})")
        lines.extend("  "+s for s in items[:3])

    gaps = []
    blocks = intervals(speech)
    for (_, end, prev), (start, _, _) in zip(blocks, blocks[1:]):
        gaps.append((start-end, f"{stamp(end)} to {stamp(start)} ({start-end:.3f} s) after {ref(prev)}"))
    section("Longest possible silences between voices", [s for _, s in sorted(gaps, reverse=True)])
    phrases, tails, subjects = {}, {}, defaultdict(list)
    repeats, jokes, questions, apologies, boss, ai, unfinished = ([] for _ in range(7))
    story = ranking = None
    places = set()
    for i, r in enumerate(rows):
        t = r["low"]
        if r["speaker"] == "viewer" and ("?" in t or re.match(r"^(who|why|what|which|where|how|when|can you|would you)\b", t)):
            if not answered(r, (p for p in rows[i+1:] if p["speaker"] == "maya")):
                questions.append(("Simulated " if r["simulated"] else "")+ref(r))
        if r["speaker"] != "maya":
            continue
        key = " ".join(r["words"])
        if key and key in phrases:
            repeats.append(ref(phrases[key])+" and "+ref(r))
        elif len(r["words"]) >= 5:
            tail = tuple(r["words"][-5:])
            if tail in tails:
                first = tails[tail]
                jokes.append(ref(first, " ".join(first["text"].split()[-7:]))+" and "+ref(r, " ".join(r["text"].split()[-7:])))
            tails.setdefault(tail, r)
        phrases.setdefault(key, r)
        for w in sorted(r["topics"]):
            subjects[w].append(r)
        if re.search(r"\b(sorry|apologi[sz]e|my apologies|my bad)\b", t):
            context = " ".join(p["low"] for p in rows[max(0,i-3):i] if r["start"]-p["end"] < 35)
            if not re.search(r"\b(wrong|mistake|incorrect|missed|stop|actually|meant|for|because|interrupted|forgot|misread)\b", t) and not re.search(r"\b(wrong|mistake|incorrect|stop|actually|meant|no|missed|interrupt\w*)\b", context):
                apologies.append(ref(r))
        if re.search(r"\b(i(?:'m| am) (?:in charge|the boss|running the show)|i (?:run|own|control) (?:this|the) (?:stream|show)|the show is mine|i take over)\b", t):
            boss.append(ref(r))
        if re.search(r"\b(as an?|i(?:'m| am) (?:just )?an?) (?:ai|a\.i|artificial intelligence)\b", t):
            ai.append(ref(r))
        if re.search(r"\b(once upon a time|(?:tell|here's|start|telling|begin).{0,28}\bstory|our story begins)\b", t):
            if story:
                unfinished.append("Story "+ref(story))
            story = r
        if re.search(r"\b(the end|happily ever after|end of (?:the|my|our) story|in the end|ever since|and that's how)\b", t):
            story = None
        if re.search(r"\b(top (?:3|three)|let's rank|number (?:three|3)|third place)\b", t):
            if ranking and (3 in places or "top " in t or "let's rank" in t):
                unfinished.append("Ranking "+ref(ranking))
                places.clear()
                ranking = None
            ranking = ranking or r
        if ranking:
            for n, ordinal, word in [(3,"third","three"),(2,"second","two"),(1,"first","one")]:
                if re.search(rf"(?:\bnumber |#)(?:{n}|{word})\b|\b{ordinal}(?: place|[,:])", t):
                    places.add(n)
            if len(places) == 3:
                ranking = None
                places.clear()
    for kind, start in [("Story",story), ("Ranking",ranking)]:
        if start:
            unfinished.append(kind+" "+ref(start))
    recurring = []
    seen = set()
    for term, hits in sorted(subjects.items(), key=lambda pair: -len(pair[1])):
        times = tuple(r["start"] for r in hits)
        if len(hits) >= 3 and times not in seen:
            recurring.append(f"{term} ({len(hits)} lines) "+ref(hits[0])+" to "+ref(hits[-1]))
            seen.add(times)
    section("Repeated lines", repeats)
    section("Possible repeated jokes or endings", jokes)
    section("Possible recurring subjects", recurring)
    section("Possible unanswered viewer questions", questions)
    section("Possible apologies without a clear reason", apologies)
    section("Possible claims of being in charge", boss)
    section("Possible AI self-descriptions", ai)
    section("Possible unfinished stories or rankings", unfinished)
    return "\n".join(lines)+"\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("transcript", type=Path)
    parser.add_argument("-o", "--output", type=Path, help="New local text file")
    args = parser.parse_args()
    try:
        result = report(read(args.transcript))
        if args.output:
            with args.output.open("x", encoding="utf-8") as output:
                output.write(result)
        else:
            print(result, end="")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
