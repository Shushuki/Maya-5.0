"""Takes the background away from a picture, and makes a small one four times larger. ComfyUI does it on this PC with BiRefNet and Real-ESRGAN.

ComfyUI gives back the enlarged picture and the mask. They are put together here, so a large picture needs no second run. What goes to
ComfyUI goes to its temp folder, which it empties at every start, so nothing of the clipboard stays behind."""
import asyncio
import contextlib
import ctypes
import io
import sys
import uuid
from pathlib import Path
import aiohttp
import places
from config import BASE

FOLDER = places.OUTPUT/'dropzone'
DONE = FOLDER/'done'
KINDS = ('.png','.jpg','.jpeg','.webp','.bmp')
SMALL = 1536            # the longest side that is still enlarged four times. Larger ones keep their size
LARGEST = 8192          # a longer side is made smaller first
MOST = 50               # pictures in one round
PICTURE = 'jarvis-cutout-picture'

def flow(large):
    """The workflow. large: also enlarge."""
    nodes = {'1':dict(class_type='LoadImage',inputs=dict(image=PICTURE)),
             '2':dict(class_type='LoadBackgroundRemovalModel',inputs=dict(bg_removal_name='birefnet.safetensors')),
             '3':dict(class_type='RemoveBackground',inputs=dict(bg_removal_model=['2',0],image=['1',0],resolution=1024)),
             '4':dict(class_type='MaskToImage',inputs=dict(mask=['3',0])),
             '5':dict(class_type='PreviewImage',inputs=dict(images=['4',0]))}
    if large:
        nodes |= {'6':dict(class_type='UpscaleModelLoader',inputs=dict(model_name='RealESRGAN_x4plus.safetensors')),
                  '7':dict(class_type='ImageUpscaleWithModel',inputs=dict(upscale_model=['6',0],image=['1',0])),
                  '8':dict(class_type='PreviewImage',inputs=dict(images=['7',0]))}
    return nodes

def ready(image):
    """An RGB picture in the right direction and of a size that fits. A transparent one is put on white, like most programs show it."""
    from PIL import Image,ImageOps
    image = ImageOps.exif_transpose(image)
    if 'A' in image.getbands() or image.info.get('transparency') is not None:
        image = image.convert('RGBA')
        white = Image.new('RGBA',image.size,'white')
        image = Image.alpha_composite(white,image)
    image = image.convert('RGB')
    if min(image.size)<16:
        raise ValueError('That picture is too small.')
    if max(image.size)>LARGEST:
        image.thumbnail((LARGEST,LARGEST),Image.LANCZOS)
    return image

def join(image,mask):
    """The picture with the mask as its transparency. Coloured edges of the old background become clean."""
    from PIL import Image
    import numpy as np
    mask = mask.convert('L')
    if mask.size!=image.size:
        mask = mask.resize(image.size,Image.LANCZOS)
    # A mask of almost nothing or almost everything: there is no subject to cut out
    share = float(np.asarray(mask.resize((256,256))).mean())/255
    out = image.convert('RGB').convert('RGBA')
    out.putalpha(mask)
    return out,share

async def cut(images,tell,check=lambda:None,save=None):
    """images: [PIL pictures], RGB. tell(share, words). save(n, picture, share of the picture that is kept) is called for each one as soon as it is ready."""
    import comfy_hub
    from PIL import Image
    t = comfy_hub.tools()
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=None,sock_connect=5,sock_read=60)) as c:
        for n,image in enumerate(images):
            check()
            large = max(image.size)<=SMALL
            data = await asyncio.to_thread(encoded,image,'PNG')
            form = aiohttp.FormData()
            form.add_field('image',data,filename='jarvis_'+uuid.uuid4().hex[:12]+'.png',content_type='image/png')
            form.add_field('type','temp')
            await t.answers()
            async with c.post(t.base()+'/api/upload/image',data=form) as r:
                name = (await r.json(content_type=None)).get('name') if r.status==200 else None
            if not name:
                raise t.Trouble('ComfyUI did not take the picture.')
            nodes = flow(large)
            nodes['1']['inputs']['image'] = name+' [temp]'
            async def part(share,words,n=n):
                await tell((n+share)/len(images),words)
            _,outputs = await comfy_hub.run(nodes,part,check)
            async def got(node):
                rows = t.results({node:outputs.get(node) or {}})
                if not rows:
                    raise t.Trouble('ComfyUI gave no picture back.')
                async with c.get(t.base()+'/api/view',params=dict(filename=rows[0][0],subfolder=rows[0][1],type=rows[0][2])) as r:
                    if r.status!=200:
                        raise t.Trouble('ComfyUI did not hand over the picture.')
                    return Image.open(io.BytesIO(await r.read()))
            mask,big = await got('5'),await got('8') if large else image
            picture,share = await asyncio.to_thread(join,big,mask)
            await save(n,picture,share)

def encoded(image,kind):
    out = io.BytesIO()
    image.save(out,kind)
    return out.getvalue()

# ---- the clipboard ----

def look():
    """(picture, number of the clipboard) or (None, number). A copied picture file counts too."""
    from PIL import Image,ImageGrab
    number = ctypes.windll.user32.GetClipboardSequenceNumber() if sys.platform=='win32' else 0
    try:
        found = ImageGrab.grabclipboard()
    except (OSError,ValueError):
        found = None
    if isinstance(found,list):
        found = next((Path(f) for f in found if Path(f).suffix.lower() in KINDS),None)
        found = Image.open(found) if found else None
    return found,number

def give(image,number=None):
    """Puts a picture on the clipboard: as PNG with transparency, and as a normal picture on white for programs that want that. False when
    something else was copied in the meantime."""
    user,kernel = ctypes.WinDLL('user32',use_last_error=True),ctypes.WinDLL('kernel32',use_last_error=True)
    user.OpenClipboard.argtypes = [ctypes.c_void_p]
    user.SetClipboardData.argtypes = [ctypes.c_uint,ctypes.c_void_p]
    user.SetClipboardData.restype = ctypes.c_void_p
    kernel.GlobalAlloc.restype = kernel.GlobalLock.restype = ctypes.c_void_p
    kernel.GlobalAlloc.argtypes = [ctypes.c_uint,ctypes.c_size_t]
    kernel.GlobalLock.argtypes = kernel.GlobalUnlock.argtypes = kernel.GlobalFree.argtypes = [ctypes.c_void_p]
    from PIL import Image
    white = Image.new('RGBA',image.size,'white')
    white.alpha_composite(image)
    png,bmp = encoded(image,'PNG'),encoded(white.convert('RGB'),'BMP')[14:]        # a DIB is a BMP without its first 14 bytes
    if number is not None and user.GetClipboardSequenceNumber()!=number:
        return False
    for _ in range(10):
        if user.OpenClipboard(None):
            break
        __import__('time').sleep(.05)
    else:
        return False
    try:
        if number is not None and user.GetClipboardSequenceNumber()!=number:
            return False
        user.EmptyClipboard()
        for kind,data in ((user.RegisterClipboardFormatW('PNG'),png),(8,bmp)):
            handle = kernel.GlobalAlloc(2,len(data))
            spot = kernel.GlobalLock(handle)
            ctypes.memmove(spot,data,len(data))
            kernel.GlobalUnlock(handle)
            if not user.SetClipboardData(kind,handle):
                kernel.GlobalFree(handle)
        return True
    finally:
        user.CloseClipboard()

# ---- the dropzone ----

def waiting():
    """The pictures in the dropzone that have no result yet, oldest first."""
    if not FOLDER.is_dir():
        return []
    files = [p for p in FOLDER.iterdir() if p.is_file() and not p.is_symlink() and p.suffix.lower() in KINDS]
    def new(p):
        done = result(p)
        return not done.is_file() or done.stat().st_mtime<p.stat().st_mtime
    return sorted((p for p in files if new(p)),key=lambda p:p.stat().st_mtime)[:MOST]

def result(p):
    return DONE/(p.name+'.png' if p.suffix.lower()!='.png' else p.name)

def keep(image,path):
    path.parent.mkdir(parents=True,exist_ok=True)
    part = path.with_name(path.name+'.part')
    try:
        part.write_bytes(encoded(image,'PNG'))
        part.replace(path)
    finally:
        with contextlib.suppress(OSError):
            part.unlink(missing_ok=True)
    return path

def opened(path):
    from PIL import Image
    with Image.open(path) as image:
        return ready(image)
