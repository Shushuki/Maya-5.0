"""Small wording helpers shared by plugins."""
import re

SWAP = {'my':'your','mine':'yours','i':'you','me':'you','am':'are',"i'm":'you are','im':'you are',"i've":'you have','our':'your','we':'you','myself':'yourself'}

ADDRESS = re.compile(r"\b(?:https?://|www\.)\S+|\b[\w-]+(?:\.[\w-]+)*\.(?:com|net|org|tv|io|gg|no|de|uk|app|dev|me)(?:/\S*)?(?![\w@])",re.I)
PLACE = re.compile(r"\b[A-Za-z]:[\\/][^\"'|<>\n,;]*|\\\\[^\s,;]+")
def aloud(text):
    """The same text without what nobody can listen to: a web address becomes the name of its site, a path its last folder."""
    def site(m):
        name = re.sub(r'^(?:https?://)?(?:www\.)?','',m[0],flags=re.I).split('/')[0].split('?')[0]
        return (name.split('.')[-2] if '.' in name else name).capitalize()+' page'
    return PLACE.sub(lambda m:re.split(r'[\\/]',m[0].strip(' .\\/'))[-1].strip() or 'a folder',ADDRESS.sub(site,text))

def you(text):
    """Say the user's words back to him: "my truck" becomes "your truck"."""
    return re.sub(r"[A-Za-z']+",lambda m:SWAP.get(m[0].lower(),m[0]),text)
