from score import TALKS, score, Path, json
assert len(TALKS)==40
for i,t in enumerate(TALKS,1):
    assert t["id"]==i and len(t["lines"])==5
    assert all(l['human'] and l['note'] and l['cues'] for l in t['lines'])
    assert score(dict(id=i,answers=['']*5))[0]['no topic cue']==5
def run(name):
    return score(json.loads(Path(__file__).with_name(name+'.json').read_text())[0])
assert sum(run('good')[0].values())==0
counts,lengths,quotes=run('bad')
assert list(counts.values())==[1,2,1,5,2,1],counts
assert all('“' in q for q in quotes)
assert lengths[3]==3
print('PASS 40 talks, 200 turns, clean and flagged samples')
