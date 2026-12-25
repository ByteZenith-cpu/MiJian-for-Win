"""A dedicated topmost note form. No passwords or notes go into account data."""
import tkinter as tk
import notes
import desktop as d
from inputbar import label,BLUE,INK,WHITE,GRAY,FONT,RED
from cipherbox import CipherBox

class NoteWindow:
    def __init__(self,app,token=None):
        self.app=app
        self.token=token
        self.timer=None
        self.win=w=tk.Toplevel(app.r,bg=WHITE)
        w.withdraw()
        w.title('密笺 · 加密备忘录')
        w.attributes('-topmost',True)
        w.attributes('-toolwindow',True)
        w.resizable(False,False)
        w.protocol('WM_DELETE_WINDOW',self.close)
        w.bind('<Escape>',lambda e:self.close())
        self.frame=p=tk.Frame(w,bg=WHITE,padx=20,pady=16)
        p.pack(fill='both',expand=True)
        reading=token is not None
        label(p,'读给自己的密信' if reading else '给自己写一条密信',20,INK,True).pack(fill='x')
        intro=('输入加密时的口令。解密只在本机进行。' if reading else
               '只把密文存进备忘录。换一台设备，用同一口令阅读。')
        label(p,intro,14).pack(fill='x',pady=(5,14))
        self.body=None
        if not reading:
            self.body=self.text_area(5)
            self.body.bind('<KeyPress>',self.reset_timeout)
            self.body.bind('<<Paste>>',self.reset_timeout)
            label(p,'专用口令   ·   15 至 256 个字符，建议用随机长口令',13,INK,True).pack(fill='x',pady=(12,4))
        else:
            label(p,'备忘录口令',14,INK,True).pack(fill='x',pady=(0,4))
        self.secret=self.entry()
        self.confirm=None
        if not reading:
            label(p,'再输入一次',13,INK,True).pack(fill='x',pady=(9,4))
            self.confirm=self.entry()
        self.msg=label(p,'忘记口令无法找回，请与密文分开保管。' if not reading else '解密后 60 秒自动隐藏。',13,
                       wraplength=436,justify='left')
        self.msg.pack(fill='x',pady=(10,8))
        self.actions=tk.Frame(p,bg=WHITE)
        self.actions.pack(fill='x')
        self.button('解密阅读' if reading else '加密并复制',self.apply,True)
        self.button('取消',self.close)
        self.reset_timeout()
        w.update_idletasks()
        self.center()
        w.deiconify()
        w.grab_set()
        w.lift()
        (self.secret if reading else self.body).focus_force()

    def center(self):
        w=self.win
        w.update_idletasks()
        _,(l,t,r,b)=d.input_anchor()
        x=(l+r-w.winfo_reqwidth())//2
        y=max(t,(t+b-w.winfo_reqheight())//2-12)
        w.geometry(f'+{x}+{y}')

    def text_area(self,height):
        t=tk.Text(self.frame,width=42,height=height,font=(FONT,-16),bg='#F1F4FC',fg=INK,
                  relief='flat',wrap='char',padx=10,pady=8,undo=False,exportselection=False)
        t.pack(fill='x')
        for event in ('<<Copy>>','<<Cut>>'):t.bind(event,lambda e:'break')
        return t

    def entry(self):
        box=tk.Frame(self.frame,bg='#F1F4FC',padx=10,pady=7)
        box.pack(fill='x')
        field=tk.Entry(box,show='●',width=40,bg='#F1F4FC',font=(FONT,-16),fg=INK,
                       exportselection=False,relief='flat')
        field.pack(fill='x')
        field.bind('<KeyPress>',self.reset_timeout)
        field.bind('<Return>',lambda e:self.confirm.focus_set() if field==self.secret and self.confirm else self.apply())
        for event in ('<<Copy>>','<<Cut>>'):field.bind(event,lambda e:'break')
        return field

    def button(self,title,fn,primary=False):
        b=tk.Button(self.actions,text=title,command=fn,bg=BLUE if primary else '#EBEEFF',
                    fg=WHITE if primary else BLUE,font=(FONT,-14,'bold'),padx=14,pady=6,
                    relief='flat',bd=0,cursor='hand2')
        b.pack(side='right',padx=(8,0))

    def reset_timeout(self,event=None):
        if self.timer:self.win.after_cancel(self.timer)
        self.timer=self.win.after(300000,self.close)

    def close(self):
        if self.win.winfo_exists():
            self.win.destroy()
        self.token=self.body=self.confirm=self.secret=None
        self.app.memo=None

    def apply(self):
        try:
            if self.token is None:
                cipher=notes.lock(self.body.get('1.0','end-1c'),self.secret.get(),self.confirm.get())
                self.finish(None,cipher)
            else:
                self.finish(notes.unlock(self.token,self.secret.get()))
        except ValueError as e:
            self.msg.config(text=str(e),fg=RED)
            self.secret.delete(0,'end')
            if self.confirm:self.confirm.delete(0,'end')
            self.secret.focus_set()
        except Exception:
            self.msg.config(text='操作未完成，请检查剪贴板后重试。',fg=RED)

    def finish(self,plain,cipher=None):
        if self.timer:self.win.after_cancel(self.timer)
        for child in self.frame.winfo_children():child.destroy()
        self.token=self.secret=self.confirm=self.body=None
        p=self.frame
        if plain is None:
            label(p,'已加密给自己',20,BLUE,True).pack(fill='x')
            label(p,'把下方完整密文粘贴到备忘录。换设备后，复制密文，\n点「读信」并输入口令。删除原件前请先试读一次。',14).pack(fill='x',pady=12)
            self.output=CipherBox(p,self.app,cipher)
            self.output.copy()
        else:
            label(p,'给自己的密信',20,INK,True).pack(fill='x',pady=(0,10))
            t=self.text_area(10)
            t.insert('1.0',plain)
            t.config(state='disabled')
            t.focus_set()
            label(p,'60 秒后自动隐藏，按 Esc 可立即关闭。',13).pack(fill='x',pady=10)
        self.actions=tk.Frame(p,bg=WHITE)
        self.actions.pack(fill='x')
        self.button('完成' if plain is None else '立即隐藏',self.close,True)
        self.center()
        if plain is not None:self.timer=self.win.after(60000,self.close)
