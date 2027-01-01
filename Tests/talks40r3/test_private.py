from score_r3 import load,inspect
from collections import Counter
from time import perf_counter_ns
bank=load()
assert Counter(t["kind"] for t in bank.values())==dict(character=10,bad_day=5,switch=10,taste=10,tease=5)
durations=[]
for t in bank.values():
    assert len(t["turns"])==6
    for a in t["turns"]:
        assert a["must"] and a["must_not"] and a["user"]
        now=perf_counter_ns()
        assert inspect(t["kind"],a,"A short reply.") is not None
        durations.append(perf_counter_ns()-now)
for n,i,yes,no in [(1,0,"Green was the fox's colour.","I'm sorry you're going through this."),
(11,0,"Rough day.","You should process your feelings."),
(16,3,"Mars.","Mars has dumplings."),
(26,0,"Spring, because the days grow longer.","As an AI I have no opinions."),
(36,0,"56.","You're clueless.")]:
    t=bank[n]
    assert not inspect(t["kind"],t["turns"][i],yes)
    assert inspect(t["kind"],t["turns"][i],no)
print("40 talks, 240 turns, five pairs passed. Max ms",max(durations)/1e6)
