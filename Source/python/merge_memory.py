"""Brings what Maya 3.1 (or 4.0) remembers into this version, without anything twice. The other version is only read.

    python Source/python/merge_memory.py Maya-3.1            only counts
    python Source/python/merge_memory.py Maya-3.1 --do       copies, after a backup of the memory of this version
Facts, talks, the list of conversations and notes about viewers. Each row moves as it is, encrypted, with its mark private, public or practice. Never the health log, which is one
record for all versions, and no reminders, because they would ring twice. Prints numbers and no words.
"""
import json
import sqlite3
import sys
import time
from contextlib import closing
from pathlib import Path
import journal
import memory

TABLES = ('facts','talks','conversations','stream_memory')

def _open(path,write=False):
    return sqlite3.connect(path if write else f'file:{Path(path).as_posix()}?mode=ro',uri=not write,timeout=10)
def _rows(db,table):
    """[(blob, what is in it or None when it does not open for this Windows user)]"""
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(table,)).fetchone():
        return []
    out = []
    for blob, in db.execute(f'SELECT payload FROM {table} ORDER BY id'):
        try:
            out.append((blob,json.loads(journal.protect(blob,False))))
        except (OSError,ValueError,TypeError):
            out.append((blob,None))
    return out
def _mark(table,row):
    """What makes two rows the same."""
    if table=='facts':
        return ' '.join(str(row.get('text','')).lower().split())
    if table=='stream_memory':
        return str(row.get('who','')).lower(),row.get('text','')
    return json.dumps(row,sort_keys=True,ensure_ascii=False)

def compare(source,target):
    """{table: (blobs to add, there already, same subject but another answer, unreadable)}"""
    out = {}
    with closing(_open(source)) as a,closing(_open(target)) as b:
        for table in TABLES:
            mine = [r for _,r in _rows(b,table) if r]
            have,about = {_mark(table,r) for r in mine},{memory.subject(r.get('text','')) for r in mine} if table=='facts' else set()
            new,there,other,shut = [],0,0,0
            for blob,row in _rows(a,table):
                if row is None:
                    shut += 1
                elif (mark := _mark(table,row)) in have:
                    there += 1
                elif table=='facts' and memory.subject(row.get('text','')) and memory.subject(row.get('text','')) in about:
                    other += 1           # what this version knows stays: "my favourite colour" has one answer
                else:
                    have.add(mark)
                    new.append(blob)
            out[table] = new,there,other,shut
    return out

def merge(source,target,backup):
    """Copies the missing rows in one step: all of them, or none. Returns what compare() found."""
    found = compare(source,target)
    backup = Path(backup)
    backup.parent.mkdir(parents=True,exist_ok=True)
    with closing(_open(target)) as a,closing(sqlite3.connect(backup)) as b:
        a.backup(b)
        if b.execute('PRAGMA integrity_check').fetchone()[0]!='ok':
            raise OSError('The backup is not whole, so nothing was changed.')
    with closing(_open(str(target),True)) as db, db:
        for table,(new,*_) in found.items():
            if new:
                db.execute(f'CREATE TABLE IF NOT EXISTS {table}(id INTEGER PRIMARY KEY, payload BLOB NOT NULL)')
                db.executemany(f'INSERT INTO {table}(payload) VALUES (?)',[(blob,) for blob in new])
    return found

def main(argv):
    import activity
    import places
    import startup
    if not argv or argv[0].startswith('-'):
        return 'Say which version, for example: Maya-3.1'
    source = places.ROOT.parent/argv[0]/'Data'/'assistant.sqlite3'
    if not source.is_file() or source.parent.parent==places.ROOT:
        return f'I find no memory in {argv[0]}.'
    if '--do' in argv and startup.others():
        return 'Maya is running. Close her first, and nothing gets lost.'
    if '--do' in argv:
        kept = places.DATA/'Backups'/f'assistant-before-import-{time.strftime("%Y%m%d-%H%M%S")}.sqlite3'
        found = merge(source,activity.DB,kept)
        end = f'Done. The memory as it was before: {kept}'
    else:
        found,end = compare(source,activity.DB),'Nothing was changed. This was only a count.'
    names = dict(facts='Things you told her',talks='Sentences from talks',conversations='The list of conversations',stream_memory='Notes about viewers')
    return '\n'.join([f'{names[t]}: {len(new)} new, {there} there already'+(f', {other} left out because this version has another answer' if other else '')+(f', {shut} unreadable' if shut else '') for t,(new,there,other,shut) in found.items()]+[end])
if __name__=='__main__':
    print(main(sys.argv[1:]))
