"""Talking on without "Hey Maya". The microphone part is in python/voice.py, and conversation.py decides which sentences are for her.

"Conversation mode on": she always listens. "Conversation mode off": only after "Hey Maya". "Conversation mode normal": for some seconds
after each answer. "Set conversation mode to 30 seconds" changes how long.
"""
import re
import conversation
import engine
import phrases
from registry import choice, jarvis_tool, schema

NAME = r"(?:the |your )?(?:conversation|follow[- ]?up|hands[- ]?free) mode"
ON = re.compile(rf"(?:(?:turn|switch) on {NAME}|(?:turn|switch) {NAME} on|{NAME} on|(?:start|enable|activate) {NAME}|let'?s (?:just )?(?:talk|have a conversation)|(?:start|have) a conversation(?: with me)?)", re.I)
OFF = re.compile(rf"(?:(?:turn|switch) off {NAME}|(?:turn|switch) {NAME} off|{NAME} off|(?:stop|end|disable|deactivate) {NAME})", re.I)
AUTO = re.compile(rf"(?:(?:set |switch |put )?{NAME}(?: back)?(?: to)? (?:normal|auto(?:matic)?|standard))", re.I)
LONG = re.compile(rf"(?:set |make )?{NAME}(?: to| for)? (\d+) seconds?", re.I)
HOW = re.compile(rf"(?:is {NAME} (?:on|off)|{NAME} status|{NAME})", re.I)
END = re.compile(r"(?:that'?s all|that is all|stop listening|end (?:the |this |our )?conversation|stand by|good ?bye|bye(?: bye)?)(?: for now| now| thanks| thank you)?", re.I)

@jarvis_tool(
    "set_conversation_mode",
    "Talking on without 'Hey Maya'. on: she always listens. off: only after 'Hey Maya'. normal: for some seconds after each answer. end: this conversation is over.",
    schema(("mode",), mode=choice("on", "off", "normal", "end", "status"), seconds=dict(type="integer")),
    "low"
)
def set_conversation_mode(mode: str = "status", seconds: int = 0) -> str:
    voice = getattr(conversation.stage.session(), "voice", None)
    if mode == "end":
        if conversation.mode()[0] == "on":
            conversation.mode("auto")
        if voice:
            voice.closing = True             # this very answer opens nothing again
        return "Okay. Say Hey Maya when you want me."
    if not engine.three():
        return "Talking on without my name works with Maya 3 only. Say: switch to Maya 3."
    now, length = conversation.mode({"on": "on", "off": "off", "normal": "auto"}.get(mode), seconds or None)
    if now == "on":
        return "Conversation mode is on. I listen all the time, so just talk to me."
    if now == "off":
        if voice:
            voice.closing = True
        return "Conversation mode is off. Say Hey Maya before each sentence."
    return f"Conversation mode is normal. After each answer you can go on for {length} seconds without my name."

def parse(text: str):
    s = phrases.tidy(text)
    if found := LONG.fullmatch(s):
        return "set_conversation_mode", dict(mode="normal", seconds=int(found[1]))
    for rule, mode in ((ON, "on"), (OFF, "off"), (AUTO, "normal"), (HOW, "status")):
        if rule.fullmatch(s):
            return "set_conversation_mode", dict(mode=mode)
    if END.fullmatch(s) and conversation.mode()[0] == "on":
        return "set_conversation_mode", dict(mode="end")
    return None
