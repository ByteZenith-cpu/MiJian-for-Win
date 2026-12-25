"""Only the user's selected Windows IME and this focused field receive the draft."""
import asyncio,threading
import tkinter as tk
from PIL import ImageTk,Image
import desktop as d
import shortcuts as sc
from cipherbox import CipherBox
from core import match,seal,card,need

BLUE='#272CC4'
INK='#131C40'
GRAY='#566280'
RED='#A62C3A'
WHITE='#FFFFFF'
FONT='Microsoft YaHei UI'

def label(parent,title,size=13,fg=GRAY,bold=False,**kw):
    return tk.Label(parent,text=title,font=(FONT,-size,'bold' if bold else 'normal'),
                    bg=WHITE,fg=fg,padx=0,pady=0,bd=0,anchor='w',**kw)

def surface(app,anchor):
    w=tk.Toplevel(app.r,bg=WHITE,highlightbackground='#AFB8E8',highlightcolor=BLUE,highlightthickness=1)
    w.withdraw()
    w.overrideredirect(True)
    w.attributes('-topmost',True)
    head=tk.Frame(w,bg=WHITE)
    head.pack(fill='x',padx=12,pady=(8,5))
    w.logo=ImageTk.PhotoImage(app.img.resize((22,22),Image.Resampling.LANCZOS))
    tk.Label(head,image=w.logo,bg=WHITE,bd=0).pack(side='left')
    label(head,'密笺',14,BLUE,True).pack(side='left',padx=(6,11))
    w.anchor=anchor
    return w,head

def reveal(w,target):
    d.position_bar(w,w.anchor)
    w.deiconify()
    w.update_idletasks()
    w.lift()
    d.u.SetForegroundWindow(d.w.HWND(d.u.GetAncestor(w.winfo_id(),2)))
    target.focus_force()

def notice(app,message,anchor):
    w=tk.Toplevel(app.r,bg=INK)
    w.withdraw()
    w.overrideredirect(True)
    w.attributes('-topmost',True)
    tk.Label(w,text='密笺    '+message,bg=INK,fg=WHITE,font=(FONT,-14),padx=14,pady=9).pack()
    d.position_bar(w,anchor)
    hwnd=d.w.HWND(d.u.GetAncestor(w.winfo_id(),2))
    d.u.SetWindowLongW(hwnd,-20,d.u.GetWindowLongW(hwnd,-20)|0x08000000)
    w.deiconify()
    w.after(2200,w.destroy)
    return w

def read_bar(app,author,body,h):
    w,head=surface(app,d.input_anchor(h))
    label(head,'15 秒  ·  Esc',12).pack(side='right')
    label(head,author,14,INK,True,wraplength=280,justify='left').pack(side='left')
    t=tk.Text(w,font=(FONT,-17),width=42,height=2,wrap='char',relief='flat',
              padx=12,pady=6,bg='#F4F6FF',fg=INK,exportselection=False)
    t.insert('1.0',body)
    t.config(state='disabled')
    t.pack(fill='x',padx=9,pady=(1,9))
    t.bind('<<Copy>>',lambda e:'break')
    w.bind('<Escape>',lambda e:w.destroy())
    w.after(15000,w.destroy)
    reveal(w,t)
    def fit():
        rows=t.count('1.0','end','displaylines')[0]
        t.config(height=min(7,max(1,rows)))
        if rows>7:label(head,'滚动查看',12,BLUE).pack(side='right',padx=5)
        d.position_bar(w,w.anchor)
    w.after(50,fit)
    return w

class InputBar:
    def __init__(self,app,h=None,name=None):
        self.app,self.h=app,h
        app.clear_result()
        self.name=self.token=None
        self.automatic=False
        self.identity=card(app.st.me)
        self.timer=None
        self.lost_focus=False
        self.reading=self.closed=False
        self.win,head=surface(app,d.input_anchor(h))
        w=self.win
        app.writer=w
        app.submit=self.send
        close=label(head,'×',19,GRAY,cursor='hand2')
        close.pack(side='right',padx=(10,0))
        close.bind('<Button-1>',self.cancel)
        self.pick=tk.Menubutton(head,text='正在识别… ▾',bg=WHITE,fg=INK,activebackground='#EDF0FF',
                                font=(FONT,-14,'bold'),relief='flat',padx=3,pady=0,cursor='hand2',
                                wraplength=150,justify='left')
        self.pick.pack(side='left')
        self.menu=menu=tk.Menu(self.pick,tearoff=False,font=(FONT,-14))
        menu.add_command(label='搜索联系人…',command=lambda:w.after_idle(self.search))
        menu.add_command(label='＋ 添加联系人',command=lambda:w.after_idle(self.add))
        menu.add_separator()
        for person in sorted(app.st.book)[:12]:
            menu.add_command(label=person,command=lambda n=person:self.select(n,False))
        self.pick.configure(menu=menu)
        self.draft=tk.Text(w,font=(FONT,-18),width=42,height=1,wrap='char',bd=0,relief='flat',
                           padx=10,pady=8,insertbackground=BLUE,insertwidth=2,bg='#F0F3FF',
                           fg=INK,undo=False,exportselection=False)
        t=self.draft
        t.pack(fill='x',padx=8,pady=(8,0),before=head)
        head.pack_configure(pady=(5,6))
        self.send_key=app.shortcuts['S']
        self.key_hint='' if self.send_key==sc.OFF else '  '+app.key_label('S')
        self.action=tk.Button(head,text='加密'+self.key_hint,command=self.send,
                             font=(FONT,-13,'bold'),bg=BLUE,fg=WHITE,activebackground='#1E229E',
                             activeforeground=WHITE,relief='flat',cursor='hand2',padx=9,pady=1,
                             state='disabled',disabledforeground='#C7CBFF',bd=0)
        self.action.pack(side='right')
        self.hint=label(head,'',12,wraplength=155,justify='left')
        self.hint.pack(side='left',padx=6)
        self.counter=label(w,'',12)
        w.bind('<Escape>',self.cancel)
        w.protocol('WM_DELETE_WINDOW',self.cancel)
        t.bind('<KeyPress>',self.on_key)
        t.bind('<<Modified>>',self.changed)
        for event in ('<<Copy>>','<<Cut>>'):
            t.bind(event,lambda e:'break')
        self.reset_timer()
        if name:self.select(name,False)
        elif h:self.identify()
        else:self.fallback('请选择收件人')
        reveal(w,t)
        w.after(300,self.check_focus)

    def on_key(self,event):
        if self.send_key!=sc.OFF and sc.event_value(event)==self.send_key:
            return self.send()

    def check_focus(self):
        if self.closed:return
        if self.win.state()=='withdrawn' or self.win.grab_current():
            self.lost_focus=False
            self.win.after(250,self.check_focus)
            return
        current=self.win.focus_displayof()
        lost=not current or current.winfo_toplevel()!=self.win
        if lost and self.lost_focus:
            self.close()
            return
        self.lost_focus=lost
        self.win.after(250,self.check_focus)

    def reset_timer(self):
        if self.timer:self.win.after_cancel(self.timer)
        self.timer=self.win.after(180000,self.close)

    def identify(self):
        # Capture before taking focus, then run OCR without blocking composition.
        region=self.app.st.data['box']
        if not region:
            self.fallback('请在状态栏框选姓名' if self.app.shortcuts['T']==sc.OFF else '按 '+self.app.key_label('T')+' 框选姓名')
            return
        try:image=d.capture(self.h,region)
        except Exception:
            self.fallback('标题不可用，请手选联系人')
            return
        self.reading=True
        def work():
            try:title=asyncio.run(d.recognize(image))
            except Exception:title=''
            self.app.events.put(('identified',(self,title)))
        threading.Thread(target=work,daemon=True).start()

    def identified(self,title):
        if self.closed or not self.reading:return
        self.reading=False
        name=match(title,self.app.st.book)
        if name:self.select(name,True)
        elif not title:self.fallback('未识别，请手选联系人')
        else:self.no_match('未匹配，请手选联系人')

    def fallback(self,reason):
        name=self.app.st.last_recipient()
        if not name:return self.no_match(reason)
        self.select(name,False)
        suffix='' if self.app.st.book[name]['verified'] else ' · 安全码未核对'
        self.hint.config(text='上次联系人'+suffix,fg='#96521B')
        if self.win.winfo_viewable():d.position_bar(self.win,self.win.anchor)

    def no_match(self,reason):
        self.pick.config(text='选联系人 ▾')
        self.hint.config(text=reason,fg=RED)
        if self.win.winfo_viewable():d.position_bar(self.win,self.win.anchor)

    def select(self,name,recognized):
        self.reading=False
        dest=self.app.st.book[name]
        self.name,self.token=name,dest['card']
        self.automatic=bool(recognized and self.h and dest['verified'])
        self.pick.config(text=name+' ▾')
        status='已核对' if self.automatic else ('手选 · 已核对' if dest['verified'] else '安全码未核对')
        self.hint.config(text=status,fg=GRAY if dest['verified'] else RED)
        self.action.config(text=('加密填入' if self.automatic else '加密复制')+self.key_hint)
        self.validate()
        if self.win.winfo_viewable():
            d.position_bar(self.win,self.win.anchor)
            self.draft.focus_set()

    def validate(self):
        body=self.draft.get('1.0','end-1c')
        size=len(body.encode())
        self.counter.config(text=f'{size} / 1200 字节',fg=RED if size>1200 else GRAY)
        if size>=900:self.counter.pack(anchor='e',padx=12,pady=(0,5))
        else:self.counter.pack_forget()
        enabled=self.token and body.strip() and size<=1200
        self.action.config(state='normal' if enabled else 'disabled')
        return body

    def changed(self,event=None):
        if self.closed or not self.draft.edit_modified():return
        self.draft.edit_modified(False)
        self.reset_timer()
        self.validate()
        self.win.after(10,self.resize)

    def resize(self):
        if self.closed:return
        lines=self.draft.count('1.0','end','displaylines')[0]
        height=min(5,max(1,lines))
        if int(self.draft['height'])!=height:self.draft.config(height=height)
        self.win.update_idletasks()
        if (self.win.winfo_reqheight()!=self.win.winfo_height() or
            self.win.winfo_reqwidth()!=self.win.winfo_width()):
            d.position_bar(self.win,self.win.anchor)
        self.draft.see('insert')

    def search(self):
        self.open_picker(self.app.find_contact)

    def add(self):
        self.open_picker(self.app.add,True)

    def open_picker(self,dialog,adding=False):
        self.reading=False
        self.win.withdraw()
        def resume(name):
            if self.closed:return
            if name:
                if adding and len(self.app.st.book)<=12:
                    self.menu.add_command(label=name,command=lambda:self.select(name,False))
                self.select(name,False)
            elif not self.token:self.no_match('请选择收件人')
            self.lost_focus=False
            self.win.after(60,lambda:reveal(self.win,self.draft))
        dialog(done=resume)

    def close(self):
        if self.closed:return
        self.closed=True
        self.draft.delete('1.0','end')
        self.win.destroy()
        self.app.writer=self.app.submit=None

    def cancel(self,event=None):
        self.close()
        if self.h:d.u.SetForegroundWindow(d.w.HWND(self.h))
        return 'break'

    def send(self,event=None):
        if self.closed or not self.token:return 'break'
        try:
            st=self.app.st
            peer=st.book.get(self.name,{})
            need(peer.get('card')==self.token and self.identity==card(st.me))
            body=self.validate()
            if self.action['state']=='disabled':return 'break'
            encrypted=seal(body,self.token,st.me)
        except Exception:
            self.hint.config(text='未完成，请检查名片及正文',fg=RED)
            return 'break'
        try:st.remember(self.token)
        except OSError:pass
        anchor=self.win.anchor
        self.close()
        w,head=surface(self.app,anchor)
        self.app.result=w
        label(head,'已加密给  '+self.name,14,INK,True,wraplength=265).pack(side='left')
        close=label(head,'×',20,GRAY,cursor='hand2')
        close.pack(side='right')
        close.bind('<Button-1>',lambda e:self.app.clear_result())
        w.bind('<Escape>',lambda e:self.app.clear_result())
        self.output=CipherBox(w,self.app,encrypted)
        d.position_bar(w,anchor)
        w.deiconify()
        copied=self.output.copy()
        if self.h:d.u.SetForegroundWindow(d.w.HWND(self.h))
        if copied and self.automatic and peer.get('verified'):
            w.after(300,lambda:self.insert(encrypted))
        elif copied:self.output.status.config(text='已复制密文，请手动粘贴')
        return 'break'

    def insert(self,encrypted):
        try:
            st=self.app.st
            peer=st.book.get(self.name,{})
            need(not self.app.writer and card(st.me)==self.identity)
            need(peer.get('card')==self.token and peer.get('verified'))
            need(match(d.title(self.h,st.data['box']),st.book)==self.name)
            need(d.clipboard()==encrypted)
            d.paste(self.h)
            if hasattr(self,'output'):self.output.status.config(text='已尝试填入，请检查微信')
        except Exception:
            if hasattr(self,'output'):self.output.status.config(text='未填入，请核对会话并手动复制',fg=RED)
