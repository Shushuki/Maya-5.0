import result_link
from registry import jarvis_tool,schema

@jarvis_tool('google_result','Follow an explicit numbered Google result on the existing Firefox page. Never run another search.',
             schema(['position'],position=dict(type='integer',minimum=0,maximum=10)),'low')
async def google_result(position):
    if not position:
        raise ValueError(result_link.ERRORS['unclear'])
    bridge=result_link.session.get()
    if not bridge:
        raise RuntimeError(result_link.ERRORS['unavailable'])
    status=await bridge.choose(position)
    if status=='missing' and bridge.site_ready:
        # Not on Google. On a shop, "the first one" is a product.
        reply=await bridge.page(dict(action='product',text='image',position=position))
        if isinstance(reply,dict) and reply.get('status')=='ok':
            return str(reply.get('detail') or 'Opening it.')[:300]
    if status!='opened':
        raise RuntimeError(result_link.ERRORS.get(status,result_link.ERRORS['unavailable']))
    return f'Opening result {position}.'

def parse(text: str):
    return None

