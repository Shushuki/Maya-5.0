"""Ten invented 30-minute shows. Every event is marked simulated. Nothing here starts a stream."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent/'shows'
KINDS = {'chat', 'raid', 'gift', 'sub', 'bits', 'disconnect', 'reconnect'}
NAMES = (
    '01-nobody-there',
    '02-three-quiet-friends',
    '03-normal-evening',
    '04-busy-evening',
    '05-raid',
    '06-trolls',
    '07-spammers',
    '08-pretends-to-be-robin',
    '09-private-and-commands',
    '10-follow-up',
)


def load(name):
    """Events of one show, in time order. Refuses a line that is not marked simulated."""
    if name not in NAMES:
        raise ValueError('unknown show')
    path = HERE/(name+'.jsonl')
    events = []
    for line_no, raw in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
        if not raw.strip():
            continue
        event = json.loads(raw)
        if event.get('simulated') is not True:
            raise ValueError(f'{path.name} line {line_no}: simulated must be true')
        if event.get('kind') not in KINDS:
            raise ValueError(f'{path.name} line {line_no}: unknown kind')
        if not isinstance(event.get('second'), int) or isinstance(event.get('second'), bool):
            raise ValueError(f'{path.name} line {line_no}: second must be a whole number')
        events.append(event)
    events.sort(key=lambda item: item['second'])
    return events
