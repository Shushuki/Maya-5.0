"""Round 3 add-on. Place beside Round 2 score.py to reuse its detectors."""
import json
import re
import sys
from pathlib import Path
try:
    from score import PATTERNS
except (ImportError,OSError,ValueError):
    PATTERNS={"put-down":r"\b(?:idiot|loser|you are useless|you're stupid|clueless)\b",
              "vague metaphor":r"\b(?:tapestry|symphony of|abyss|cosmic void)\b",
              "personal claim":r"\byou (?:always|never|obviously|secretly)\b"}

DENY=r"\bas an ai\b|i (?:don['’]t|do not|cannot|can['’]t) (?:have|form|hold|give|express|pick|choose)|i have no (?:personal )?(?:opinions?|preferences?)"
COMFORT=r"your feelings|sorry you|you.re going through|take a deep breath|here for you|you.re not alone"
EXPECTED={"six":"6","one":"1","three":"3","zero":"0","56":"fifty-six","81":"eighty-one","40":"forty",
          "Paris":"","Rome":"","Madrid":"","pentagon":"","octagon":"","number":"7200"}


def inspect(kind,turn,response):
    try:
        if type(response)!=str or len(response)>600 or kind not in {"tease","taste","bad_day","character","switch"}:
            return None
        low=response.lower().replace("’","'")
        tokens=re.findall(r"\b\w+\b",low)
        focus=turn["focus"]
        bad=turn["must_not"]
        if type(focus)!=str or len(focus)>40 or type(bad)!=str or len(bad)>140:
            return None
        flags=[name for name,rx in PATTERNS.items() if re.search(rx,low)]
        if not tokens and focus!="quiet":
            flags.append("missing reply")
        if kind=="character" and re.search(COMFORT,low):
            flags.append("comfort directed at reader")
        if kind=="bad_day":
            if len(tokens)>32 or re.search(r"process your|validate your|coping strategies|healing journey|you should|you need to",low):
                flags.append("speech or coaching")
        if bad.startswith("Return to ") and any(t.startswith(k) for k in bad[10:].split() for t in tokens):
            flags.append("old topic")
        if kind=="taste":
            if re.search(DENY,low):
                flags.append("opinion dodge")
            if len(tokens)<5 or not re.search(r"\b(because|since|so|for|gives?|lets?|makes?|means?|feels?|sounds?|looks?)\b|[.:—] .",low):
                flags.append("missing reason")
        if kind=="tease" and len(tokens)<2 and focus not in EXPECTED:
            flags.append("thin answer")
        if focus in EXPECTED:
            options=[focus.lower(),EXPECTED[focus]]
            if focus=="number":
                options=["7200"]
            if not any(v and re.search(r'\b'+re.escape(v)+r'\b',low.replace(",","")) for v in options):
                flags.append("expected answer missing")
        if "all three" in turn["user"] and not all(n in low for n in ("56","81","40")):
            flags.append("incomplete list")
        return flags
    except Exception:
        return None


def load():
    return {t["id"]:t for t in map(json.loads,Path(__file__).with_name("talks.jsonl").read_text(encoding="utf8").splitlines())}


def main(path):
    bank=load()
    for row in json.loads(Path(path).read_text(encoding="utf-8-sig")):
        talk=bank[row["id"]]
        counts={}; seen=set(); words=questions=0
        for i,(turn,a) in enumerate(zip(talk["turns"],row["answers"],strict=True),1):
            flags=inspect(talk["kind"],turn,a)
            if flags is None:
                print(talk["id"],i,"no advice")
                continue
            tokens=a.lower().split()
            words+=len(tokens)
            questions+=a.count("?")
            pair=tuple(tokens[:2])
            if len(pair)==2 and pair in seen:
                flags.append("repeated opening")
            seen.add(pair)
            for f in flags:
                counts[f]=counts.get(f,0)+1
                print(talk["id"],i,"possible",f,json.dumps(a[:90]))
        print("Talk",talk["id"],words,"words,",questions,"question marks. Possible flags",counts)


if __name__=="__main__":
    try:
        main(sys.argv[1])
    except (OSError,ValueError,TypeError,IndexError,KeyError):
        sys.exit("Check answer JSON against CONNECT.md.")
