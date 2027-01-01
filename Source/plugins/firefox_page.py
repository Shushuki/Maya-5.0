import result_link
import activity
from registry import jarvis_tool,choice,schema

ERRORS={
    'helper':'The Firefox helper is not loaded. Open about:debugging in Firefox, choose This Firefox, then Load Temporary Add-on.',
    'attach':'I do not have access to this page. Click the Maya Tab Control button in Firefox to allow it, or right-click the button to allow all sites.',
    'changed':'The page or active tab changed. Select the connected page and try again.',
    'loading':'That page is still loading. Try again when it finishes.',
    'missing':'I could not find that on the page. Try “List the menu” or a different name.',
    'duplicate':'Several items match. Use a more specific name or close one of the menus.',
    'blocked':'I left that control alone. Complete sensitive actions and form submissions yourself.',
    'no_search':'I see no search box on this page. If it is behind an icon, say “click search” first.',
    'not_google':'I do not see Google in front in Firefox. Say “Search Google for” and what you want.',
    'no_text':'The Google search box is empty. Tell me what to search for.',
    'old_helper':'That needs Firefox helper 2.10 or newer. Load it from the firefox-helper folder in about:debugging.',
    'no_price':'I see no product at that price on this page.',
    'same_price':'Several products have that price. Say the number, such as “open the second product”.',
    'no_products':'I could not identify that product in the loaded listings.',
    'prices':'I could not compare all listed prices in one currency.',
    'timeout':'The page did not confirm in time. Check it before repeating the command.',
    'back_failed':'Firefox could not go back on this tab.',
    'clarify':'Give me one menu or search instruction at a time.',
    'unavailable':'The Firefox helper lost contact. Reconnect the page using its toolbar button.'}

@jarvis_tool('firefox_page','Explicit navigation, price checks, scrolling and search input on a site you connect in Firefox.',
             schema(['action'], action=choice('click','product','price','lowest','list','cheapest','page','menu','up','down','top','bottom','back','focus','search','clarify','google','google_type','google_submit','google_open','site_search'),
                    position=dict(type='integer',minimum=1,maximum=10),text=dict(type='string',minLength=1,maxLength=200),
                    where=choice('any','front','maybe','here','page','web')),'low')
async def firefox_page(action,text='',position=0,where=''):
    bridge=result_link.session.get()
    if bridge and not bridge.page_ready:
        where={'page':'any','web':'maybe'}.get(where,where)     # helper older than 2.11
    if action=='clarify':
        reply={'status':'clarify'}
    elif not bridge or not (bridge.google_ready if action.startswith('google') else bridge.site_ready):
        reply={'status':'helper'}
    elif action=='site_search' and not bridge.search_ready or action=='price' and not bridge.shop_ready:
        reply={'status':'old_helper'}
    else:
        reply=await bridge.page(dict(action=action,text=text,position=position,**(dict(where=where) if where else {})))
    if not isinstance(reply,dict):
        reply={'status':'unavailable'}
    status=reply.get('status')
    if not isinstance(status,str) or status not in (*ERRORS,'ok'):
        status='unavailable'
    # Only how many words, never which ones
    activity.event('firefox_page',action+' / '+status+(f' / {len(text.split())} words' if status in ('missing','duplicate','blocked') else ''))
    if where in ('maybe','web') and (status in ('helper','not_google') or action=='google_open' and status!='ok'):
        raise result_link.Elsewhere()
    if status!='ok':
        options=reply.get('options')
        extra=''
        if status in ('missing','duplicate','same_price') and isinstance(options,list):
            labels=[s[:48] for s in options[:4] if isinstance(s,str) and s.strip()]
            if labels:
                extra=(' ' if status=='same_price' else ' Visible options: ')+', '.join(labels)+'.'
        raise RuntimeError(ERRORS[status]+extra)
    detail=reply.get('detail','')
    if not isinstance(detail,str):
        raise RuntimeError(ERRORS['unavailable'])
    return detail[:600] or 'Done.'

def parse(text: str):
    return None

