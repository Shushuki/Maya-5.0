"""Fixed wording for remembering and forgetting, so the model never decides what is stored."""
import re
import time
import memory
import retell

KEEP = re.compile(r"(?:please )?(?:keep|save|remember) (?:this|that|it|everything|all of (?:this|that)|what we (?:said|talked about|did))(?: talk| conversation| session| story)? from (?:the |our |this |that )?(?:last )?practi[cs]e(?: session| mode)?|(?:please )?(?:keep|save|remember) (?:this|the|our) (?:last )?practi[cs]e(?: session)?",re.I)
SESSIONS = re.compile(r"(?:please )?(?:(?P<yes>(?:always |from now on )*(?:remember|keep|save))|(?P<no>(?:stop|quit) (?:remembering|keeping|saving)|(?:don'?t|do not|never) (?:remember|keep|save)|forget)) (?:all |the |our |my |your )*practi[cs]e (?:sessions|talks|conversations)(?: from now on| any ?more)?",re.I)
# "What do you remember about me", however it is asked, and "what else"
_ALL = r"(?:about me|of me|about myself|about your (?:boss|owner|user))"
ME = re.compile(rf"(?:(?:so|and|ok(?:ay)?|well|now|maya|hey)[, ]+)*(?:(?:can|could) you )?(?:please )?(?:(?:tell me |say |list )?(?:again )?(?:what|everything|all|the things|which things)(?: all)?(?: (?:that|things))? (?:do )?(?:you )?(?:still |actually |really )*(?:remember|know|have saved|have stored|have learned|learned|have) {_ALL}|(?:do|can) you (?:still |even |actually )*(?:remember|know) (?:anything|something|things|stuff) {_ALL}|what (?:have|did) i (?:tell|told) you {_ALL}|what (?:do|have) you (?:got |have )?(?:saved |stored )?{_ALL})(?: (?:so far|until now|right now|now|by now|at all|today|again|please))*",re.I)
MORE = re.compile(rf"(?:and |ok(?:ay)? |so )*(?:what|anything|something) (?:else|more)(?: (?:do you|did you|you))? (?:still )?(?:know|remember|have)(?: {_ALL})?|(?:and |ok(?:ay)? )*(?:do you (?:know|remember) )(?:anything|something) (?:else|more)(?: {_ALL})?|tell me more {_ALL}",re.I)
JUST_MORE = re.compile(r"(?:(?:and|ok(?:ay)?|yes|yeah|sure|please)[, ]+)*(?:what else|anything else|tell me more|more|go on|the rest|tell me the rest|yes|yes please|yeah)(?: please)?",re.I)

DAY = re.compile(rf"(?:forget|delete|erase|wipe) (?:everything |all |what )?(?:(?:of|from|about|we (?:said|talked about)|i (?:said|told you)) )?(?P<when>{retell._WHEN})(?: completely)?",re.I)
ABOUT = re.compile(r"(?:delete|erase|wipe) (?:all )?(?:our|the|my) (?:saved )?(?:talks?|conversations?|sentences) (?:about|on|with) (?P<a>.+)",re.I)
JOKE = re.compile(r"(?:what|which) (?:was|were) (?:that|the|your|this|those) (?:funny )?jokes?\b.*|(?:tell me|repeat|say) (?:that|the) joke (?:again|from .+|that .+)|(?:what|which) joke (?:did|was|made)\b.*",re.I)
def parse(s):
    low = s.lower()
    if KEEP.fullmatch(s):
        return 'keep_practice',dict(way='this')
    if m := SESSIONS.fullmatch(s):
        return 'keep_practice',dict(way='always' if m['yes'] else 'never')
    if re.fullmatch(r"(?:please )?forget (?:that|this|what i (?:just )?said|what i just (?:said|told you)|the last (?:thing|sentence))(?: again| please)?",low):
        return 'forget_that',{}
    if re.fullmatch(r"(?:delete|erase|wipe) (?:all|all of) (?:our|the|my) (?:saved )?(?:talks|conversations)",low):
        return 'forget_talks',dict(when='all')
    if m := DAY.fullmatch(s):
        return 'forget_talks',dict(when=m['when'].lower())
    if m := ABOUT.fullmatch(s):
        return 'forget_talks',dict(about=m['a'][:200])
    if new := memory.fixed(s):
        return 'correct_memory',dict(text=new[0][:300],was=new[1][:300])
    if JOKE.fullmatch(s) or retell.parse(s) and not re.fullmatch(r'what did (?:i|we) ask(?: you)?(?: (?:today|yesterday))?|summari[sz]e my day',low):
        return 'our_talks',dict(text=s[:200])
    m = re.fullmatch(r"(?:(?:always |also )?remember|don'?t forget|do not forget|keep in mind|make a mental note)(?:(?: that| this)?[:,]?| the following[:,]?) (.+)",s,re.I)
    if m and not re.match(r'(?:when|what|who|where|how|why|if|me|the time|it|him|her|them|us)\b(?! (?:is|are|was))',m[1],re.I):
        text = m[1].strip(' "\'“”')
        todo = re.match(r'to (.+)',text,re.I)
        return 'remember',dict(text=('I want to '+todo[1] if todo else text)[:300])
    m = re.fullmatch(r"(?:no,? |actually,? |sorry,? |i (?:said|mean|meant)(?: that)? |it'?s wrong,? |that'?s wrong,? )*((?:my|our|i (?:live in|work at|work as|drive|am called)) ?.+)",s,re.I)
    if m and not re.search(r'\b(?:not|slow|broken|open|down|stuck|frozen|and then|wrong)\b',low) and memory.corrects(m[1]):
        return 'remember',dict(text=m[1][:300])
    if re.fullmatch(r'(?:forget|delete|erase|clear|wipe) (?:everything|all|all of it|your memory|all your memor(?:y|ies))(?: (?:that )?(?:you (?:know|remember|have)(?: (?:about|on) me)?|about me|i (?:have )?told you))?',low):
        return 'forget_everything',{}
    m = re.fullmatch(r'forget (?:that |about |where |what i (?:said|told you) about |the (?:thing|part) about |the fact that )(.+)',s,re.I)
    if m and m[1].lower() not in ('it','that','this'):
        return 'forget',dict(about=m[1][:300])
    if re.fullmatch(r'(?:what|which things) (?:do you (?:remember|know)|have you (?:remembered|stored|saved))(?: about me)?|what is in your memory|(?:show|list|read)(?: me)? (?:your memory|what you (?:remember|know)(?: about me)?)|what have i (?:told|asked) you to remember',low):
        return 'recall',{}
    if ME.fullmatch(low):
        return 'recall',{}
    if JUST_MORE.fullmatch(low) and (memory.last.get('left') or retell.left) and (retell.taken() or 'else' in low and time.monotonic()-memory.last.get('at',-1e9)<120 or 'else' in low and retell.left and time.monotonic()<retell.left[0]):
        return ('recall',dict(kind='more')) if memory.last.get('left') else ('our_talks',dict(text='what else did we talk about'))
    if MORE.fullmatch(low):
        return 'recall',dict(kind='more')
    m = re.fullmatch(r'what do you (?:remember|know) about my (.+)|(?:do you remember|what do you remember about) (.+)',low)
    if m:
        about = (m[1] or m[2]).strip()
        if about in ('me','me?','us'):
            return 'recall',{}
        return 'recall',dict(about=about[:300])
    m = re.fullmatch(r'(?:what (?:did|have) (?:i|we) (?:do|done|ask|asked|ask you|asked you|talk about|talked about|work on|worked on)(?: about)?|summari[sz]e(?: my)? day|run day agent|what happened)(?: with you)?(?: (today|yesterday))?',low)
    if m:
        return 'day_agent',dict(day=m[1] or 'today')
    return None
