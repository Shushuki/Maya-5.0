# Pages of other developers

A page that `python/sections.py` knows is drawn by `../sections.js` from plain data, in Maya's design. That is enough for most pages.
For more (a canvas, a live picture), put one file here, for example `avatar.js`:

```js
import {h,card,btn} from '../../ui/kit.js'
import {section} from '../sections.js'
section('avatar',hub=>{const el=h('div.ctl');return{el,open:()=>hub.send({do:'section',id:'avatar'}),left:()=>hub.send({do:'section',id:''}),data:d=>{/* what page() in Python gave */}}})
```

Then `python Source/interface-src/maya4/build.py`. No inline scripts or styles and no addresses outside of this PC: the rules of the window do not allow them. Do not change files outside of this folder, see `docs/coordination/FILE-OWNERSHIP.md`.
