def sub(f,*pairs):
    """Exact replacements that keep the line endings. Each text must be there once."""
    b=open(f,encoding='utf-8',newline='').read(); nl='\r\n' if '\r\n' in b else '\n'
    for o,n in pairs:
        o,n=o.replace('\n',nl),n.replace('\n',nl); assert b.count(o)==1,(f,b.count(o),o[:80]); b=b.replace(o,n)
    open(f,'w',encoding='utf-8',newline='').write(b)
