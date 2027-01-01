// Puts the preview together in one file: node maya-preview/build.mjs
import {readFileSync as r,writeFileSync as w} from 'node:fs'
const d=new URL('./',import.meta.url),s=f=>{try{return r(new URL('src/'+f,d),'utf8')}catch{console.log('missing',f);return ''}}
const js=['gl.js','scenes.js','look-a.js','look-b.js','look-c.js','nature.js','look-d.js','look-e.js','look-f.js','data.js','app.js'].map(s).join('\n')
w(new URL('maya.html',d),s('page.html').replace('/*CSS*/',()=>s('style.css')).replace('/*JS*/',()=>js));console.log(js.length)
