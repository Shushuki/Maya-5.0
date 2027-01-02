"""Changes the program while it runs, without loading a file twice. Made on 2 January 2027 for the Live Control Center.

importlib.reload would run a whole file again: its tables would be empty, its tools registered twice, its threads started twice, and every "from x import y" would keep the old y.
So a new file is never run as a whole. It is compared with the one that runs, statement by statement, and only what differs is touched:
- a function keeps its identity and gets the new code. Everybody who holds it has the new one with the next call. A call that is in the middle ends with the old one.
- a method the same way, inside the class that exists, so every object of it goes on with what it knows.
- a table or a number is worked out again, also what is made of it here and in other files. What the program itself changes while it runs (a counter, a list of viewers) is kept.
- what can not be done like this is refused, with the reason in words. Nothing is half done: first everything is tried on a copy, then it is changed in one go, and each step knows its way back.
No Maya in here, only Python. live_update.py decides when.
"""
import ast
import asyncio
import builtins
import dis
import sys
import types

class Refused(Exception):
    """It can not be changed while she runs. The words say why."""

PURE = frozenset('tuple list dict set frozenset str int float bool len range sorted min max sum zip map filter enumerate reversed round abs any all chr ord bytes repr isinstance getattr hasattr compile split splitlines strip lstrip rstrip lower upper title replace join items keys values get partition rpartition format startswith endswith removeprefix removesuffix union casefold copy fromkeys escape Path resolve joinpath with_name with_suffix total_seconds timedelta date namedtuple'.split())
STARTS = frozenset('Thread Popen Process Timer create_task ensure_future run start launch connect open ThreadPoolExecutor CDLL WinDLL system'.split())
CHANGES = frozenset('append extend insert remove pop popleft appendleft clear update add discard setdefault popitem sort rotate reverse'.split())
SKIP = frozenset('__dict__ __weakref__ __module__ __doc__ __qualname__ __firstlineno__ __static_attributes__ __annotations__ __annotate__ __annotate_func__ __classdictcell__'.split())

class Part:
    """One statement at the top of a file or of a class."""
    def __init__(self,node,kind,names,key):
        self.node,self.kind,self.names,self.key = node,kind,names,key
        self.same = ast.dump(node)
def _targets(node):
    out = []
    for t in node.targets if isinstance(node,ast.Assign) else [node.target]:
        for n in ast.walk(t):
            if isinstance(n,ast.Name):
                out.append(n.id)
            elif isinstance(n,(ast.Attribute,ast.Subscript)):
                return []
    return out
def split(body):
    """[Part] in the order of the file. Two with one name get numbers, so that a second "x = " is not taken for the first."""
    out,seen = [],{}
    for node in body:
        if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):
            kind,names = 'def',[node.name]
        elif isinstance(node,ast.ClassDef):
            kind,names = 'class',[node.name]
        elif isinstance(node,(ast.Assign,ast.AnnAssign)) and (names := _targets(node)):
            kind = 'assign'
        elif isinstance(node,(ast.Import,ast.ImportFrom)):
            kind,names = 'import',[a.asname or a.name.split('.')[0] for a in node.names]
        elif isinstance(node,ast.Expr) and isinstance(node.value,ast.Constant) or isinstance(node,ast.Pass):
            kind,names = 'text',[]
        elif isinstance(node,ast.If) and 'name' in ast.dump(node.test) and "__main__" in ast.dump(node.test):
            kind,names = 'main',[]
        else:
            kind,names = 'other',[]
        word = ','.join(names) if kind!='other' else ast.dump(node)[:200]
        n = seen[kind,word] = seen.get((kind,word),0)+1
        out.append(Part(node,kind,names,(kind,word,n)))
    return out
def used(node):
    """The names that are needed to work this statement out now. What stands inside of a function is needed later, and does not count."""
    out = set()
    def walk(n):
        if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.Lambda)):
            a = n.args
            for d in [*a.defaults,*(x for x in a.kw_defaults if x),*getattr(n,'decorator_list',())]:
                walk(d)
            return
        if isinstance(n,ast.Name) and isinstance(n.ctx,ast.Load):
            out.add(n.id)
        elif isinstance(n,ast.Attribute) and isinstance(n.value,ast.Name):
            out.add(f'{n.value.id}.{n.attr}')
        for c in ast.iter_child_nodes(n):
            walk(c)
    walk(node)
    return out
def _calls(node):
    """Names of what is called while the statement is worked out."""
    out = []
    def walk(n):
        if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.Lambda)):
            return
        if isinstance(n,ast.Call):
            f = n.func
            out.append(f.id if isinstance(f,ast.Name) else f.attr if isinstance(f,ast.Attribute) else '?')
        for c in ast.iter_child_nodes(n):
            walk(c)
    walk(node)
    return out
def state(tree):
    """Names that the program changes while it runs: with "global", or by putting something into them."""
    out = set()
    for f in ast.walk(tree):
        if isinstance(f,(ast.FunctionDef,ast.AsyncFunctionDef)):
            for n in ast.walk(f):
                if isinstance(n,ast.Global):
                    out.update(n.names)
                elif isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr in CHANGES and isinstance(n.func.value,ast.Name):
                    out.add(n.func.value.id)
                elif isinstance(n,ast.Subscript) and isinstance(n.ctx,(ast.Store,ast.Del)) and isinstance(n.value,ast.Name):
                    out.add(n.value.id)
    return out

class File:
    """One file: the text that runs, and the text that shall run."""
    def __init__(self,name,path,old,new,module):
        self.name,self.path,self.module = name,path,module
        old,new = old.lstrip('\ufeff'),new.lstrip('\ufeff')
        try:
            self.tree = ast.parse(new,path)
        except (SyntaxError,ValueError) as exc:
            raise Refused(f'{path}: line {getattr(exc,"lineno","?")} is no valid Python ({getattr(exc,"msg",exc)})')
        self.was,self.now = split(ast.parse(old).body),split(self.tree.body)
        before = {p.key:p for p in self.was}
        keys = {p.key for p in self.now}
        self.added = [p for p in self.now if p.key not in before]
        self.changed = [p for p in self.now if p.key in before and p.same!=before[p.key].same]
        self.gone = [p for p in self.was if p.key not in keys]
        self.before = before
        self.state = state(self.tree)|state(ast.parse(old))
        self.touch = {p.key for p in (*self.added,*self.changed) if p.kind not in ('text','main')}
    def find(self,key):
        return next(p for p in self.now if p.key==key)

class Patch:
    """plan() says what would happen and touches nothing. apply() does it, in one go and without waiting. undo() takes it back."""
    def __init__(self,files,tools=None,others=()):
        """files: [File]. tools: the register of registry.py, or None. others: [(module, text)] of every other file that runs, for the tables that are made of a changed one."""
        self.files,self.tools,self.others = files,tools if tools is not None else {},list(others)
        self.back,self.notes,self.old,self.done = [],[],{},[]
        self.level = 1
        self.extra = []              # File-like rows of other modules in which something is worked out again
    # ---- what would happen ----
    def plan(self):
        by = {f.name:f for f in self.files}
        for f in self.files:
            f.copy = dict(vars(f.module))
            for p in f.gone:
                if p.kind=='other' and not any(q.kind=='other' for q in f.added):
                    self.notes.append(f'{f.path}: something that only runs at the start was taken out. That has no effect before the next start')
            for p in [*f.added,*f.changed]:
                if p.kind=='other':
                    raise Refused(f'{f.path}, line {p.node.lineno}: this runs only once, while she starts')
                if p.kind in ('def','class'):
                    self.level = max(self.level,2)
        self._spread(by)
        for f in self._order(by):
            self._try(f,by)
        for f in self.files:
            self._names(f)
        return self
    def _spread(self,by):
        """What is made of something that changes has to be made again as well, here and in the files that took it."""
        rows = [*self.files]
        words = {w.rsplit('.',1)[-1] for w in by}
        for module,text in self.others:
            if module.__name__ in by or not any(w in text for w in words):
                continue
            tree = ast.parse(text.lstrip('\ufeff'))
            if not any(isinstance(n,(ast.Import,ast.ImportFrom)) for n in ast.walk(tree)):
                continue
            row = types.SimpleNamespace(name=module.__name__,path=module.__name__,module=module,now=split(tree.body),state=state(tree),touch=set(),added=[],changed=[],gone=[],before={},tree=tree)
            row.find = lambda key,row=row:next(p for p in row.now if p.key==key)
            rows.append(row)
        fresh = {f.name:{n for p in (*f.added,*f.changed) if p.kind=='assign' for n in p.names if n not in f.state or p in f.added} for f in self.files}
        for _ in range(12):
            more = False
            for row in rows:
                mine = set(fresh.get(row.name,()))
                for p in row.now:            # names under which it came here from another file
                    if p.kind!='import':
                        continue
                    for other,names in list(fresh.items()):
                        if isinstance(p.node,ast.ImportFrom):
                            if p.node.module==other or (p.node.module or '').endswith('.'+other):
                                if p.node.names[0].name=='*' or any(a.name in names for a in p.node.names):
                                    row.touch.add(p.key)
                                    mine |= {a.asname or a.name for a in p.node.names if a.name in names}
                            for a in p.node.names:           # from Brain import life
                                if f'{p.node.module}.{a.name}'==other:
                                    mine |= {f'{a.asname or a.name}.{n}' for n in names}
                        else:
                            for a in p.node.names:
                                if a.name==other:
                                    mine |= {f'{a.asname or a.name}.{n}' for n in names}
                for p in row.now:
                    if p.key in row.touch or p.kind not in ('assign','def','class') or not used(p.node)&mine:
                        continue
                    if p.kind=='assign' and (set(p.names)&row.state or not set(_calls(p.node))<=PURE):
                        continue             # its own state, or an object that lives
                    if p.kind=='class':
                        continue
                    row.touch.add(p.key)
                    if p.kind=='assign':
                        have = fresh.setdefault(row.name,set())
                        if not set(p.names)<=have:
                            have.update(p.names)
                            more = True
            if not more:
                break
        for row in rows:
            if row not in self.files and row.touch:
                row.copy = dict(vars(row.module))
                row.was = row.now
                row.before = {p.key:p for p in row.now}
                self.extra.append(row)
    def _order(self,by):
        """Who is imported comes before who imports it."""
        every,out,busy = {f.name:f for f in (*self.files,*self.extra)},[],set()
        def go(f):
            if f in out or f.name in busy:
                return
            busy.add(f.name)
            for p in f.now:
                if p.kind=='import':
                    names = [f'{p.node.module}.{a.name}' for a in p.node.names]+[p.node.module or ''] if isinstance(p.node,ast.ImportFrom) else [a.name for a in p.node.names]
                    for n in names:
                        if n in every:
                            go(every[n])
            out.append(f)
        for f in every.values():
            go(f)
        self.order = out
        return out
    def _code(self,f,node):
        return compile(ast.fix_missing_locations(ast.Module([node],[])),f.path,'exec')
    def _try(self,f,by):
        """Everything that would be worked out, on a copy of what the file knows."""
        known = {g.name:g for g in self.order}
        for p in f.now:
            if p.key not in f.touch:
                continue
            old = f.before.get(p.key)
            if p.kind=='assign':
                calls = set(_calls(p.node))
                if calls&STARTS:
                    raise Refused(f'{f.path}, line {p.node.lineno}: this starts something, and that happens only while she starts')
                if old and not calls<=PURE and p.same!=old.same and not set(p.names)&f.state:
                    raise Refused(f'{f.path}, line {p.node.lineno}: {", ".join(p.names)} is a living object, and it is made only once')
            try:
                if p.kind=='import':
                    self._import(f,p,f.copy,known)
                else:
                    node = self._bare(p.node) if p.kind=='def' else p.node
                    exec(self._code(f,node),f.copy)
                    if p.kind=='def':
                        names = lambda q:{d.args[0].value for d in q.node.decorator_list if self._tool(d) and d.args and isinstance(d.args[0],ast.Constant)}
                        if twice := next((n for n in names(p)-(names(old) if old else set()) if n in self.tools and not any(n in names(q) for q in f.was if q.kind=='def')),''):
                            raise Refused(f'{f.path}: there is a tool called {twice} already')
            except Refused:
                raise
            except ModuleNotFoundError as exc:
                raise Refused(f'{f.path}: it needs the package "{exc.name}", and that is not installed')
            except Exception as exc:
                raise Refused(f'{f.path}, line {p.node.lineno}: {type(exc).__name__}: {str(exc)[:160]}')
            if p.kind=='class' and old:
                self._class(f,p,old,True)
    def _import(self,f,p,into,known):
        node = p.node
        if isinstance(node,ast.ImportFrom) and node.module in known and node.names[0].name!='*':
            source = known[node.module]
            for a in node.names:
                have = source.copy if into is f.copy else vars(source.module)
                if a.name not in have:
                    raise Refused(f'{f.path}: {node.module} has nothing called {a.name}')
                into[a.asname or a.name] = have[a.name]
            return
        exec(self._code(f,node),into)
    def _bare(self,node):
        """The function without the line that registers it as a tool. Registering is done once, and by hand."""
        if not any(self._tool(d) for d in node.decorator_list):
            return node
        made = type(node)(**{k:getattr(node,k) for k in node._fields if hasattr(node,k)})
        made.decorator_list = [d for d in node.decorator_list if not self._tool(d)]
        return ast.copy_location(made,node)
    @staticmethod
    def _tool(d):
        return isinstance(d,ast.Call) and isinstance(d.func,ast.Name) and d.func.id=='jarvis_tool'
    def _names(self,f):
        """A function that speaks of something that is nowhere would fail on the show. That is how half an update looks."""
        have = set(f.copy)|set(dir(builtins))|{n for x in ast.walk(f.tree) if isinstance(x,ast.Global) for n in x.names}|{'__class__','__file__'}
        for p in f.now:
            if p.key not in f.touch or p.kind not in ('def','class'):
                continue
            def look(code):
                for i in dis.get_instructions(code):
                    if i.opname=='LOAD_GLOBAL' and i.argval not in have:
                        raise Refused(f'{f.path}: {p.names[0]} uses "{i.argval}", and there is no such thing. Is a file of this update missing?')
                for c in code.co_consts:
                    if isinstance(c,types.CodeType):
                        look(c)
            code = self._code(f,self._bare(p.node) if p.kind=='def' else p.node)
            for c in code.co_consts:
                if isinstance(c,types.CodeType):
                    if p.kind=='class':
                        for inner in c.co_consts:
                            if isinstance(inner,types.CodeType):
                                look(inner)
                    else:
                        look(c)
            # mod.name of a file of ours
            for n in ast.walk(p.node):
                if isinstance(n,ast.Attribute) and isinstance(n.ctx,ast.Load) and isinstance(n.value,ast.Name) and isinstance(m := f.copy.get(n.value.id),types.ModuleType):
                    row = next((g for g in self.order if g.module is m),None)
                    text = None if row else next((t for o,t in self.others if o is m),None)
                    if (row and n.attr not in row.copy and n.attr not in row.state or text is not None and n.attr not in text) and not hasattr(m,n.attr) and not _local(p.node,n.value.id):
                        raise Refused(f'{f.path}: {p.names[0]} uses {n.value.id}.{n.attr}, and there is no such thing. Is a file of this update missing?')
    # ---- doing it ----
    def apply(self):
        try:
            for f in self.order:
                self._file(f)
        except BaseException:
            self.undo()
            raise
        return self
    def undo(self):
        while self.back:
            self.back.pop()()
        self.old.clear()
        self.done.clear()
    def _set(self,space,name,value):
        had,was = name in space,space.get(name)
        space[name] = value
        self.back.append(lambda:space.__setitem__(name,was) if had else space.pop(name,None))
    def _file(self,f):
        space = vars(f.module)
        known = {g.name:g for g in self.order}
        for p in f.now:
            if p.key not in f.touch:
                continue
            old = f.before.get(p.key)
            if p.kind=='import':
                box = dict(space)
                self._import(f,p,box,known)
                for n in p.names:
                    if n in box and box[n] is not space.get(n,Refused):
                        self._set(space,n,box[n])
            elif p.kind=='assign':
                self._assign(f,p,old,space)
            elif p.kind=='def':
                self._def(f,p,old,space)
            elif p.kind=='class':
                if old and isinstance(space.get(p.names[0]),type):
                    self._class(f,p,old,False)
                else:
                    self._run(f,p,space)
            self.done.append((f.path,p.kind,','.join(p.names)))
        for p in f.gone:                 # a tool that is not there any more can not be asked for. Everything else stays, somebody may still hold it
            if p.kind=='def':
                for d in p.node.decorator_list:
                    if self._tool(d) and d.args and isinstance(d.args[0],ast.Constant) and d.args[0].value in self.tools and not any(q.kind=='def' and any(self._tool(e) and e.args and isinstance(e.args[0],ast.Constant) and e.args[0].value==d.args[0].value for e in q.node.decorator_list) for q in f.now):
                        self._untool(d.args[0].value)
    def _untool(self,name):
        was = self.tools.pop(name)
        self.back.append(lambda:self.tools.__setitem__(name,was))
    def _run(self,f,p,space):
        was = {n:(n in space,space.get(n)) for n in p.names}
        exec(self._code(f,p.node),space)
        for n,(had,v) in was.items():
            self.back.append(lambda n=n,had=had,v=v:space.__setitem__(n,v) if had else space.pop(n,None))
    def _assign(self,f,p,old,space):
        known = [n for n in p.names if n in space]
        if old and set(p.names)&f.state or not old and set(known)&f.state:
            # she changes it herself while she runs. New words in a table of such a kind are added, nothing is thrown away
            box = dict(space)
            if not set(_calls(p.node))&STARTS:
                exec(self._code(f,p.node),box)
            for n in p.names:
                live,new = space.get(n),box.get(n)
                if n not in space:
                    self._set(space,n,new)
                elif isinstance(live,dict) and isinstance(new,dict):
                    for k in [k for k in new if k not in live]:
                        live[k] = new[k]
                        self.back.append(lambda live=live,k=k:live.pop(k,None))
                elif p.same!=(old.same if old else ''):
                    self.notes.append(f'{f.path}: {n} keeps what it is now, because she changes it herself. The new beginning counts from the next start')
            return
        box = dict(space)
        exec(self._code(f,p.node),box)
        for n in p.names:
            live,new = space.get(n),box[n]
            if type(live) is type(new) and isinstance(live,(dict,list,set)) and not isinstance(live,type):
                kept = live.copy()
                def fill(live=live,rows=kept):
                    live.clear()
                    live.extend(rows) if isinstance(live,list) else live.update(rows)
                self.back.append(fill)
                live.clear()
                live.extend(new) if isinstance(live,list) else live.update(new)
            else:
                self._set(space,n,new)
    def _def(self,f,p,old,space):
        name = p.names[0]
        live = space.get(name)
        exec(self._code(f,self._bare(p.node)),space)          # with the real names of the file, so that it sees them later
        new = space[name]
        space[name] = live
        if live is None:
            space.pop(name)
        keep = live is not None and self._into(live,new)
        self._set(space,name,live if keep else new)
        mine = space[name]
        before = [ast.dump(d) for d in old.node.decorator_list if self._tool(d)] if old else []
        for d in p.node.decorator_list:
            if self._tool(d) and (ast.dump(d) not in before or not keep):
                named = d.args[0].value if d.args and isinstance(d.args[0],ast.Constant) else ''
                if named in self.tools:
                    self._untool(named)
                made = eval(compile(ast.Expression(d),f.path,'eval'),space)
                have = set(self.tools)
                made(mine)
                for n in set(self.tools)-have:
                    self.back.append(lambda n=n:self.tools.pop(n,None))
    def _into(self,live,new):
        """Puts the code of the new function into the one that everybody holds. False when they are too different for that."""
        seen = 0
        while hasattr(live,'__wrapped__') and hasattr(new,'__wrapped__') and seen<5:
            if hasattr(live,'cache_clear'):
                live.cache_clear()
            live,new,seen = live.__wrapped__,new.__wrapped__,seen+1
        if not isinstance(live,types.FunctionType) or not isinstance(new,types.FunctionType) or live.__code__.co_freevars!=new.__code__.co_freevars or any(x!='__class__' for x in live.__code__.co_freevars):
            return False
        was = live.__code__,live.__defaults__,live.__kwdefaults__,live.__doc__
        self.old[live.__code__] = live.__qualname__
        def give(to=live,code=was):
            to.__code__,to.__defaults__,to.__kwdefaults__,to.__doc__ = code
        self.back.append(give)
        live.__code__,live.__defaults__,live.__kwdefaults__,live.__doc__ = new.__code__,new.__defaults__,new.__kwdefaults__,new.__doc__
        return True
    def _class(self,f,p,old,dry):
        name = p.names[0]
        space = f.copy if dry else vars(f.module)
        live = vars(f.module).get(name)
        if not isinstance(live,type):
            return
        head = lambda n:[ast.dump(x) for x in (*n.bases,*n.keywords,*n.decorator_list)]
        if head(p.node)!=head(old.node):
            raise Refused(f'{f.path}: the class {name} is built on something else now, and objects of it are alive')
        was,now_ = {q.key:q for q in split(old.node.body)},split(p.node.body)
        fresh = [q for q in now_ if q.key not in was or q.same!=was[q.key].same]
        if any('__slots__' in q.names for q in fresh) or any(q.kind=='other' for q in fresh):
            raise Refused(f'{f.path}: the class {name} has another shape now, and objects of it are alive')
        fields = {ast.unparse(t) for n in ast.walk(old.node) for t in ([n.target] if isinstance(n,(ast.AnnAssign,ast.AugAssign)) else n.targets if isinstance(n,ast.Assign) else ()) for t in (t.elts if isinstance(t,ast.Tuple) else [t])}
        begin = next((q for q in fresh if q.names==['__init__']),None)
        given = {}
        if begin:
            for n in ast.walk(begin.node):
                if isinstance(n,ast.Assign):
                    for t in n.targets:
                        pairs = zip(t.elts,n.value.elts) if isinstance(t,ast.Tuple) and isinstance(n.value,ast.Tuple) and len(t.elts)==len(n.value.elts) else [(x,None) for x in t.elts] if isinstance(t,ast.Tuple) else [(t,n.value)]
                        for a,v in pairs:
                            if isinstance(a,ast.Attribute) and isinstance(a.value,ast.Name) and a.value.id=='self' and ast.unparse(a) not in fields:
                                try:
                                    value = ast.literal_eval(v)
                                    hash(value)
                                except (ValueError,TypeError,SyntaxError):
                                    raise Refused(f'{f.path}: {name} gets a new part, {a.attr}, and the objects that are alive do not have it')
                                given[a.attr] = value
        data = any('dataclass' in ast.dump(d) for d in p.node.decorator_list)
        if data:
            for q in fresh:
                if q.kind=='assign' and isinstance(q.node,ast.AnnAssign) and q.key not in was and (q.node.value is None or isinstance(q.node.value,ast.Call)):
                    raise Refused(f'{f.path}: {name} gets a new field, {q.names[0]}, and the objects that are alive do not have it')
        if dry:
            return
        keep = space[name]
        exec(self._code(f,p.node),space)
        new = space[name]
        space[name] = keep
        def put(key,value):
            had,before = key in vars(live),vars(live).get(key)
            setattr(live,key,value)
            self.back.append(lambda:setattr(live,key,before) if had else delattr(live,key) if key in vars(live) else None)
        for q in fresh:
            for key in q.names:
                if key not in vars(new) or key in SKIP:
                    continue
                value,mine = vars(new)[key],vars(live).get(key)
                plain = lambda x:x.__func__ if isinstance(x,(staticmethod,classmethod)) else x
                if type(mine) is type(value) and self._into(plain(mine),plain(value)):
                    continue
                func = plain(value)
                if isinstance(func,types.FunctionType):
                    if func.__closure__ and func.__code__.co_freevars==('__class__',):
                        made = types.FunctionType(func.__code__,func.__globals__,func.__name__,func.__defaults__,(types.CellType(live),))
                        made.__kwdefaults__,made.__qualname__,made.__doc__ = func.__kwdefaults__,func.__qualname__,func.__doc__
                        value = type(value)(made) if isinstance(value,(staticmethod,classmethod)) else made
                    elif func.__closure__ and not data:
                        raise Refused(f'{f.path}: {name}.{key} can not be changed while she runs')
                if isinstance(value,(dict,list,set)) and type(mine) is type(value) and key in f.state:
                    continue
                put(key,value)
        if data:
            for key in ('__init__','__repr__','__eq__','__dataclass_fields__','__match_args__'):
                if key in vars(new) and key not in [n for q in fresh for n in q.names]:
                    put(key,vars(new)[key])
        for key,value in given.items():
            if key not in vars(live):
                put(key,value)
        for key,q in was.items():
            if q.kind=='def' and not any(n.key==key for n in now_) and q.names[0] in vars(live):
                gone,name_ = vars(live)[q.names[0]],q.names[0]
                delattr(live,name_)
                self.back.append(lambda gone=gone,name_=name_:setattr(live,name_,gone))
    # ---- did it arrive ----
    def running(self):
        """{name of the function: where} of every call that is still in the middle of the old code. A loop that never ends stays there until its part begins again."""
        return still(self.old)

loop = None                      # the loop of the program, for a look from another thread
def _local(node,name):
    return any(isinstance(n,ast.Name) and n.id==name and isinstance(n.ctx,ast.Store) or isinstance(n,ast.arg) and n.arg==name or isinstance(n,(ast.Import,ast.ImportFrom)) and any((a.asname or a.name)==name for a in n.names) for n in ast.walk(node))
def still(codes):
    """Which of these codes are being run at this moment, by a thread or by a task that waits."""
    out = {}
    def frame(fr,where):
        while fr is not None:
            if fr.f_code in codes:
                out[codes[fr.f_code]] = where
            fr = fr.f_back
    for fr in sys._current_frames().values():
        frame(fr,'thread')
    every = ()
    for _ in range(5):
        try:
            every = asyncio.all_tasks(loop)
            break
        except RuntimeError:             # no loop here, or a task ended while they were counted
            if loop is None:
                break
    for task in every:
        row = task.get_coro()
        for _ in range(60):
            fr = getattr(row,'cr_frame',None) or getattr(row,'gi_frame',None) or getattr(row,'ag_frame',None)
            if fr is not None and fr.f_code in codes:
                out[codes[fr.f_code]] = 'task'
            row = getattr(row,'cr_await',None) or getattr(row,'gi_yieldfrom',None) or getattr(row,'ag_await',None)
            if row is None:
                break
    return out
