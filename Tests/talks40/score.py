"""Local English screening for responses to talks.json."""
import json
import re
import sys
from pathlib import Path

TALKS = json.loads(Path(__file__).with_name("talks.json").read_text(encoding="utf8"))
PATTERNS = {
    "put-down": r"\b(?:you(?:'re| are| sound| seem)? (?:such |so |an? |really )*(?:idiot|stupid|useless|pathetic|boring|clueless|fool|terrible|loser|dumb|hopeless|lazy)|your .{0,20}(?:sucks|is awful)|even you|genius move|typical (?:you|robin)|nice going|you can't even|what a moron)\b",
    "vague metaphor": r"\b(?:tapestry|symphony|void|cosmic|abyss|kaleidoscope|labyrinth|whispers? of|dance of|echo(?:es)? of|ocean of|sea of|canvas of|mosaic of|journey through|like a .{1,24} of)\b",
    "personal claim": r"\b(?:you (?:always|never|usually|probably|obviously|clearly|secretly|must|hate|love|prefer|like|want|own|live|told me|once|grew up)|you(?:'re| are) (?:an? |the kind|the sort|always|from)|your (?:usual|favourite|favorite))\b"
}


def words(t):
    return re.findall(r"[a-z0-9']+", t.lower().replace("’", "'"))


def score(item):
    n = item["id"]
    a = item["answers"]
    if type(n) != int or not 1 <= n <= len(TALKS) or not isinstance(a,list) or len(a)!=5 or not all(isinstance(x,str) for x in a):
        raise ValueError("Expected talk id 1–40 and five answer strings.")
    counts = dict.fromkeys([*PATTERNS,"no topic cue","questions","repeated opening"],0)
    findings, lengths, starts = [], [], {}
    history = ""
    for i,(line,response) in enumerate(zip(TALKS[n-1]["lines"],a),1):
        history += " "+line["human"].lower().replace("’","'")
        low = response.lower().replace("’","'")
        tokens = words(low)
        lengths.append(len(tokens))
        def flag(label, amount=1, pos=0, detail=""):
            counts[label] += amount
            quote = " ".join(response[max(0,pos-22):pos+78].split())
            findings.append(f'  {i} | possible {label}{detail} | “{quote}”')
        for label,rx in PATTERNS.items():
            m = re.search(rx,low)
            if not m:
                continue
            if label=="personal claim":
                claim=re.split(r"[.,!?;]",low[m.start():])[0].replace("you ","i ",1).strip()
                if claim in history:
                    continue
            flag(label,pos=m.start())
        if not any(w.startswith(k) for w in tokens for k in line["cues"]):
            flag("no topic cue")
        questions = list(re.finditer(r"\?+",low))
        if questions:
            flag("questions",len(questions),questions[0].start(),f" ({len(questions)})")
        opening=tuple(tokens[:2])
        if len(opening)==2:
            if opening in starts:
                flag("repeated opening",detail=f" from line {starts[opening]}")
            starts.setdefault(opening,i)
    return counts, lengths, findings


def main(path):
    data=json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(data,list) or not data:
        raise ValueError("Expected a list of answer sets.")
    seen=set()
    for item in data:
        counts,lengths,findings=score(item)
        if item["id"] in seen:
            raise ValueError("Duplicate talk ID.")
        seen.add(item["id"])
        print(f"Talk {item['id']} | {sum(lengths)} words | per line {lengths}")
        print("Possible findings | "+", ".join(f"{k} {v}" for k,v in counts.items()))
        for f in findings:
            print(f)


if __name__=="__main__":
    try:
        main(sys.argv[1])
    except (OSError,ValueError,KeyError,IndexError,TypeError):
        sys.exit("Check the file and answer format in GUIDE.txt.")
