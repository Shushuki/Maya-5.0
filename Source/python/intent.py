"""Does a sentence of Robin ask the program to do something, or is it a part of the talk?

In a show nearly everything is talk. Before, a longer sentence, or one with a word like "forgotten", "watch" or "clip" in it, went to the brain together with
the list of all tools, and a small brain then picks one: "I keep laughing when I look at it" changed the face of the avatar. So a tool needs a sentence that is built like a request.
Used by agent.py while she is on a show with Maya 3. Commands that have a rule of their own never come this far.
"""
import re

_LEAD = r"(?:(?:hey|hi|ok|okay|so|and|then|now|well|right|alright|maya|jarvis|please|pls|quickly|just|also|first|actually)[, ]+)*"
_DO = (r"(?:search|look up|look for|google|open|close|play|pause|resume|find|remind|set|save|store|remember|forget|write|send|create|make|show|start|begin|stop|end|turn|switch|read|check|add|delete|remove|move|copy|rename|"
    r"download|install|launch|run|mute|unmute|skip|type|click|press|scroll|clip|record|take|generate|draw|translate|calculate|convert|schedule|cancel|book|order|call|text|post|tweet|upload|edit|cut|"
    r"summari[sz]e|analy[sz]e|watch|bring|pull|put|go to|go live|enable|disable|activate|deactivate|lower|raise|increase|decrease|restart|shut|lock|minimi[sz]e|maximi[sz]e|expand|list|print|sing|give|change|use|test|update|connect|disconnect|count|measure|scan|research|"
    r"empty|clean|organi[sz]e|sort|zoom|share|plan|track|log|note|navigate)")
ORDER = re.compile(rf"^\W*{_LEAD}{_DO}\b",re.I)
# "give me a break" and "stop it, you are killing me" sound like orders and are none
FIGURE = re.compile(rf"^\W*{_LEAD}(?:give (?:me|it|them|him|her|that) (?:a )?(?:break|rest|second|minute|time|chance)|stop (?:it|that)?,? ?(?:you|i|lol|haha)|check (?:this|that|it) out|(?:put|think|use|make) (?:it |that )?(?:this way|sense|your (?:brain|head|imagination))|"
    r"(?:make|take|call|give) (?:me|us|it|that) (?:laugh|smile|happy|sad|a (?:lie|win|day|truce|draw))|take (?:care|it easy|your time|a (?:guess|wild guess|breath|seat|nap))|show off|play along|run away|go (?:to (?:bed|sleep))|call me|remember when|read (?:the room|my mind)|move on)\b",re.I)
ASKED = re.compile(rf"\b(?:can|could|will|would) (?:you|u) (?:please |maybe |quickly |just |also )*{_DO}\b|\b(?:i (?:want|need)|i'd like|i would like) (?:you|u) to (?:please )?{_DO}\b|\bplease {_DO}\b|\blet'?s {_DO}\b",re.I)
# A question about something that only a tool knows. Whole words, and only when it is a question
KNOWS = re.compile(r"\b(?:topics?|bingo|poll|highlights?|roulette|who is|what is the|when is|where is|how do i|weather|forecast|news|timers?|reminders?|files?|folders?|e?mails?|inbox|calendar|appointments?|obs|twitch|clips?|discord|spotify|youtube|cpu|gpu|ram|disk|battery|clipboard|"
    r"(?:my|the|this) (?:screen|pc|computer|speakers?|headset|audio|microphone|notes?)|playing|downloads?)\b",re.I)
QUESTION = re.compile(rf"^\W*{_LEAD}(?:what|who|when|where|which|how|is|are|did|do|does|has|have|was|any)\b",re.I)
# These ask what she thinks, or are about the two of them
HERS = re.compile(r"\b(?:do|did|don'?t|would|have|are|were|will|can|could) (?:you|u) (?:\w+ )?(?:like|love|hate|think|feel|believe|enjoy|prefer|want|wish|miss|ever|agree|mind|care|know (?:that|what|how) (?:it|i)|remember|understand|scared|afraid|sure|serious|kidding|okay|ok|happy|sad|bored|tired|joking|playing (?:with|games))\b|"
    r"\bwhat (?:do|did|would) (?:you|u) (?:think|say|do|like|prefer|want|make|mean)\b|\b(?:should|am) i\b|\bdo i\b(?! (?:have|need))|\bwhy\b|\byour (?:favou?rite|opinion|taste)\b",re.I)

def task(text):
    """True when Robin wants something done, or known from outside."""
    text = text.strip()
    if ASKED.search(text):
        return True
    if ORDER.match(text):
        return not FIGURE.match(text)
    asks = '?' in text or bool(QUESTION.match(text))
    return bool(asks and KNOWS.search(text) and not HERS.search(text))

# ---- videos ----

VIDEO_TOOLS = frozenset(('generate_video_script','brainstorm_viral_topics','build_short_video','generate_video','make_maya_episode','save_tiktok_trend','draft_tiktok_comment_replies'))
_VIDEO = re.compile(r"\b(?:videos?|scripts?|tik ?toks?|shorts|short (?=video|clip|film|about)|reels?|clips?|movies?|films?|footage|animations?|animate|animated|trailers?|viral|trends?|trending|youtube|vlogs?|episodes?|chronicles|narrat\w*|voice-?over|comments?)\b",re.I)
def video(text):
    """Is this about making a video? Without such a word the tools for videos are not even offered to the brain."""
    return bool(_VIDEO.search(text))
_MAKE = r"(?:make|write|create|generate|build|produce|film|record|edit|draft|brainstorm|plan|give me|come up with|think of|need|want)"
MAKES = re.compile(rf"^\W*{_LEAD}(?:(?:can|could|will|would) you (?:please )?|i(?:'d like| would like)? (?:you to )?|help me |let'?s )?{_MAKE}\b(?=.*\b(?:videos?|scripts?|tik ?toks?|shorts|short (?=video|clip|film|about)|reels?|clips?|trailers?|ideas?|animations?)\b)",re.I)
def makes(text):
    """"I need a video script about coffee". Not "I made a video yesterday"."""
    return bool(MAKES.match(text)) and not FIGURE.match(text)
