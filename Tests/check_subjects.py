"""Offline catalogue checks. Editorial and source review are separate."""
import collections, json, re
from pathlib import Path
from itertools import combinations

KINDS='debate would_you_rather ranking story_idea what_if odd_fact human_habit unpopular_opinion chat_challenge question_of_the_day'.split()
BANNED=re.compile(r'\b(?:toast(?:er)?s?|fridges?|refrigerators?|socks?|laundry|bread\w*|politic\w*|elections?|religio\w*|church|sex\w*|illness\w*|disease\w*|self.harm|suicid\w*|medical|video games?|gaming|take over the world|taking over the world)\b',re.I)
def norm(s):return ' '.join(re.findall('[a-z0-9]+',s.lower()))
def openings(rows):
    lines=[norm(x) for row in rows for x in row['follow_ups']]
    assert len(lines)==len(set(lines)),'Duplicate follow-up'
    for size,limit in [(2,5),(3,1)]:
        counts=collections.Counter(' '.join(x.split()[:size]) for x in lines)
        repeated={x:n for x,n in counts.items() if n>limit}
        if repeated: raise ValueError(f"Repeated follow-up openings: {repeated}")

def check(rows):
    openings(rows)
    assert collections.Counter(r['kind'] for r in rows)=={k:30 for k in KINDS}
    machines=0
    for r in rows:
        fact=r['kind']=='odd_fact'
        assert set(r)==set('id kind title angle question follow_ups fiction tags'.split())|({'source'} if fact else set())
        assert all(type(r[k]) is str and norm(r[k]) for k in ('id','title','question','angle'))
        assert type(r['fiction']) is bool and r['question'].endswith('?')
        assert len(r['follow_ups'])==3
        for key in ['tags','follow_ups']:
            v=r[key]
            assert isinstance(v,list) and len(set(v))==len(v)>0 and all(type(x) is str and norm(x) for x in v)
        if fact:assert not r['fiction'] and re.fullmatch(r'https://(?:www\.nps|science\.nasa|oceanservice\.noaa)\.gov/[\w./-]+',r['source'])
        s=json.dumps(r,ensure_ascii=False)
        assert not BANNED.search(s),r['id']
        machines+=bool(re.search(r'\b(?:computer\w*|ai|artificial intelligence|appliances?|microwaves?|washing machine|dishwasher)\b',s,re.I))
    assert machines<=10
    for k in ['id','title','question','angle']:assert len({norm(r[k]) for r in rows})==len(rows),k
    for a,b in combinations(rows,2):
        x,y=[set(norm(r['title']+' '+r['question']).split()) for r in (a,b)]
        assert len(x&y)/len(x|y)<.72,(a['id'],b['id'])
    print('PASS: openings, 300 entries, 10 groups of 30, fields, uniqueness, overlap, exclusions and 30 source URLs.')
if __name__=='__main__':
    check(json.loads(Path(__file__).with_name('subjects.json').read_text(encoding='utf-8')))
