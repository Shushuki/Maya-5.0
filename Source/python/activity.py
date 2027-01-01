"""Local preferences and bounded, metadata-only event history."""
import sqlite3
from contextlib import closing
from datetime import datetime
from config import DATA

DB = DATA/'assistant.sqlite3'

def query(sql,*args):
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS prefs (key TEXT PRIMARY KEY, val INTEGER)')
        db.execute('CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, stamp TEXT, tool TEXT, event TEXT, ms INTEGER)')
        return db.execute(sql,args).fetchall()

def preferences():
    return {k:bool(v) for k,v in query('SELECT key,val FROM prefs')}

def save(key,value):
    query('INSERT OR REPLACE INTO prefs VALUES (?,?)',key,int(value))

def event(name,status,ms=None):
    from journal import note
    if name!='turn':
        note(name,status)
    try:
        query('INSERT INTO events(stamp,tool,event,ms) VALUES (?,?,?,?)',
              datetime.now().astimezone().isoformat(timespec='seconds'),name,status,ms)
        query('DELETE FROM events WHERE id <= (SELECT max(id)-500 FROM events)')
    except sqlite3.Error:
        print('Activity database unavailable')

def recent():
    return query('SELECT stamp,tool,event,ms FROM events ORDER BY id DESC LIMIT 500')
