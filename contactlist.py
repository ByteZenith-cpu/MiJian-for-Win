"""Local search suggestions. Never used to infer a WeChat recipient."""
import tkinter as tk
import unicodedata
from functools import lru_cache
from inputbar import BLUE,GRAY,INK,WHITE,FONT,label

def fold(s):
    return unicodedata.normalize('NFKC',s).casefold()

@lru_cache(maxsize=2048)
def aliases(name):
    from pypinyin import lazy_pinyin
    parts=lazy_pinyin(fold(name),errors=lambda s:list(s))
    return fold(name),''.join(parts),''.join(part[:1] for part in parts)

def score(term,fields):
    best=4
    for field in fields:
        if term==field:return 0
        if field.startswith(term):best=min(best,1)
        elif term in field:best=min(best,2)
    if best<4:return best
    # Match non-adjacent characters in order, e.g. 张明 → 张小明.
    if len(term)>=2:
        for field in fields[:3]:
            letters=iter(field)
            if all(ch in letters for ch in term):return 3
    return 4

def search(book,query):
    terms=fold(query).split()
    if not terms:return sorted(book)
    results=[]
    for name,person in book.items():
        fields=(*aliases(name),fold(person.get('email','')))
        ranks=[score(term,fields) for term in terms]
        if max(ranks)<4:results.append((sum(ranks),name))
    return [name for _,name in sorted(results)]

class ContactList:
    def __init__(self,parent,book,choose,changed,selected=None,rows=5):
        self.book,self.choose,self.changed=book,choose,changed
        top=tk.Frame(parent,bg=WHITE)
        top.pack(fill='x',pady=(0,8))
        label(top,'搜索',14,INK,True).pack(side='left',padx=(0,10))
        self.query=tk.StringVar(top)
        self.entry=tk.Entry(top,textvariable=self.query,bg='#F0F3FF',fg=INK,bd=0,
                            font=(FONT,-16),insertbackground=BLUE,width=12)
        self.entry.pack(side='left',fill='x',expand=True,ipady=5)
        clear=label(top,'清空',14,BLUE,True,cursor='hand2')
        clear.pack(side='left',padx=12)
        clear.bind('<Button-1>',lambda e:self.clear())
        self.count=label(top,'',13,GRAY)
        self.count.pack(side='right')
        self.box=tk.Listbox(parent,height=rows,font=(FONT,-16),relief='flat',bg=WHITE,fg=INK,
            highlightthickness=0,selectbackground='#E9ECFF',selectforeground=BLUE,
            activestyle='none',exportselection=0)
        scroll=tk.Scrollbar(parent,command=self.box.yview)
        scroll.pack(side='right',fill='y')
        self.box.config(yscrollcommand=scroll.set)
        self.box.pack(fill='x')
        self.box.bind('<<ListboxSelect>>',lambda e:self.changed(self.current()))
        self.box.bind('<Double-Button-1>',self.accept)
        self.box.bind('<Return>',self.accept)
        self.entry.bind('<Return>',self.accept)
        self.entry.bind('<Down>',lambda e:self.move(1))
        self.entry.bind('<Up>',lambda e:self.move(-1))
        self.entry.bind('<Escape>',lambda e:self.clear() if self.query.get() else None)
        trace=self.query.trace_add('write',lambda *args:self.filter())
        self.entry.bind('<Destroy>',lambda e:self.query.trace_remove('write',trace))
        self.filter(selected)
        self.entry.focus_set()

    def clear(self):
        self.query.set('')
        self.entry.focus_set()
        return 'break'

    def filter(self,selected=None):
        self.names=search(self.book,self.query.get())
        self.box.delete(0,'end')
        self.count.config(text=f'{len(self.names)} / {len(self.book)} 人')
        for name in self.names:
            person=self.book[name]
            status='已核对' if person['verified'] else '安全码未核对'
            self.box.insert('end',f"  {name}   ·   {status}     {person.get('email','')}")
        if self.names:self.select(self.names.index(selected) if selected in self.names else 0)
        else:self.changed(None)

    def select(self,i):
        self.box.selection_clear(0,'end')
        self.box.selection_set(i)
        self.box.activate(i)
        self.box.see(i)
        self.changed(self.names[i])

    def move(self,delta):
        if self.names:
            old=self.box.curselection()
            self.select(max(0,min(len(self.names)-1,(old[0] if old else 0)+delta)))
        return 'break'

    def current(self):
        selection=self.box.curselection()
        if selection:return self.names[selection[0]]

    def accept(self,event=None):
        name=self.current()
        if name:self.choose(name)
        return 'break'
