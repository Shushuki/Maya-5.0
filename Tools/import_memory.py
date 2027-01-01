"""Brings what another Maya knows into this one, as a safe copy. The other one is only read.

    python import_memory.py --from old   --to Maya-3.1        the installation in Documents/Jarvis
    python import_memory.py --from Maya-3.1 --to Maya-4.0     only when Robin asks for it
Databases are copied with the backup function of SQLite, opened read-only. What is encrypted stays encrypted: it opens for this Windows user only.
The health log is not copied. It is one record for all versions (Config/places.json, health_file).
What was in the target before is kept in Backups. "--only memory" leaves out what she made (videos, songs, pictures).
"""
import argparse,shutil,sqlite3,sys,time
from pathlib import Path
MAYA = Path(__file__).resolve().parents[1]
OLD,JAR = Path.home()/'Documents/Jarvis/Jarvis-2.1-Results/jarvis',Path('C:/Jarvis')
NEVER = ('seizure',)
SMALL = ('chat_highlight.txt','chat_memories.jsonl','cross_session_lore.json','highlights.jsonl','live_poll.txt','live_trivia.txt','trivia_scores.json','maya_soul.json','maya_training_data.jsonl','maya_upgrade_ideas.json','maya_stream_lore.json',
    'maya_arguments.json','maya_memory.json','maya_feeds.json','my_speech_map.json','last_transcript.txt','stream_bingo.json','twitch_regulars.json','youtube_channels.json','github_watch.json','sitdown_briefing.json','convo_lock.json','Maya_Modelfile')
MADE = ('Songs','Podcast_Hosts','Raw_Clips','Video_Output','Voice_Samples','Cloned_Audio','Browser_Captures','Resolve_Timelines','Resolve')
done = []
def database(a,b):
    b.parent.mkdir(parents=True,exist_ok=True)
    src = sqlite3.connect(f'file:{a.as_posix()}?mode=ro',uri=True); dst = sqlite3.connect(b)
    try:
        src.backup(dst); ok = dst.execute('PRAGMA integrity_check').fetchone()[0]
        same = all(src.execute(f'SELECT count(*) FROM "{t}"').fetchone()==dst.execute(f'SELECT count(*) FROM "{t}"').fetchone() for t, in dst.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall())
    finally: src.close(); dst.close()
    done.append(f'{b.name}: {"whole" if ok=="ok" and same else "PROBLEM"}')
    if ok!='ok' or not same: raise SystemExit('The copy of the database is not whole. Nothing else was done.')
def copy(a,b):
    if any(n in a.name.lower() for n in NEVER) or not a.exists(): return 0
    if a.is_dir():
        b.mkdir(parents=True,exist_ok=True); n = sum(copy(x,b/x.name) for x in sorted(a.iterdir())); return n
    if a.name.endswith(('.bak','.log','.sqlite3-wal','.sqlite3-shm','.sqlite3-journal')): return 0
    if a.suffix=='.sqlite3': database(a,b); return 1
    b.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(a,b); return 1
def main():
    p = argparse.ArgumentParser(); p.add_argument('--from',dest='src',required=True); p.add_argument('--to',required=True); p.add_argument('--only',choices=['memory']); a = p.parse_args()
    to = MAYA/a.to; data = to/'Data'
    if not (to/'Source').is_dir(): sys.exit(f'There is no version called {a.to}.')
    if a.src!='old' and not (MAYA/a.src/'Data').is_dir(): sys.exit(f'There is no version called {a.src}.')
    if a.src==a.to: sys.exit('That is the same version.')
    if (data/'assistant.sqlite3').exists():
        keep = MAYA/'Backups'/f'{a.to}-data-before-import-{time.strftime("%Y%m%d-%H%M%S")}'
        keep.mkdir(parents=True); database(data/'assistant.sqlite3',keep/'assistant.sqlite3')
        for f in data.glob('*.json'): shutil.copy2(f,keep/f.name)
        if (data/'state').is_dir(): shutil.copytree(data/'state',keep/'state')
        print('What was there before is in',keep)
    if a.src=='old':
        n = copy(OLD/'python/learned_data',data); s = sum(copy(JAR/f,data/'state'/f) for f in SMALL)+copy(JAR/'Contacts',data/'state/Contacts')
        copy(JAR/'vts_token.txt',to/'Config/secrets/vts_token.txt')
        w = copy(OLD/'docs/workspace',data/'workspace')+copy(OLD/'docs/recordings',data/'recordings')
        m = 0 if a.only else copy(OLD/'outputs',data/'output')+copy(OLD/'songs',data/'output/Songs')+sum(copy(JAR/f,data/'output'/f) for f in MADE)
    else:
        src = MAYA/a.src/'Data'; n = sum(copy(f,data/f.name) for f in sorted(src.iterdir()) if f.is_file()); s = copy(src/'state',data/'state')+copy(src/'themes',data/'themes'); w = copy(src/'workspace',data/'workspace'); m = 0 if a.only else copy(src/'output',data/'output')
    print(f'Memory and settings: {n} files. Small files of the shows: {s}. Notes: {w}. What she made: {m}.\n'+'\n'.join(done)+'\nThe health log was not touched.')
main()
