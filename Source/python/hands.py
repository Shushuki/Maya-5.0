"""Keys and clicks only when the user's own sentence asks for them.

A chatbot can pick a tool by mistake. For a tool that types into, or clears, whatever window is in front, that is not harmless, so such
a tool looks here first: at the words of the user in this turn, never at what a model, a web page or a viewer in chat wrote."""
import re
import journal

NO = 'I pressed nothing, because you did not ask me to {}. Say it in one sentence, for example: {}.'

def asked(pattern):
    """True when the sentence that is answered right now has one of these words. Without a sentence of the user it is always False."""
    row = journal.current.get()
    return bool(row and re.search(rf'\b(?:{pattern})\b',row.text or '',re.I))
