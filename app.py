if __name__=='__main__':
    import multiprocessing
    multiprocessing.freeze_support()
import sys,os,ctypes as c,threading,queue,time,asyncio,tempfile,json
from pathlib import Path
import tkinter as tk
from tkinter import messagebox as mb
from PIL import Image,ImageTk
import qrcode
from tray import Tray
from core import State,card,code,seal,need,public,norm,encode,raw
import desktop as d
import inputbar
import shortcuts as sc
from keyeditor import Editor
from toolbar import Toolbar
from contactlist import ContactList
from notewindow import NoteWindow
from transferwindow import Transfer
import notes
import upgrade
import network
import startup
from version import VERSION
HERE=Path(__file__).resolve().parent
NAV='#10154A'; BLUE='#2527BA'; INK='#171E38'; GRAY='#53617A'; BG='#F2F4FA'; WHITE='#FFFFFF'
LIGHT='#E9ECFF'; FONT='Microsoft YaHei UI'
u=c.windll.user32
def start(fn):
    threading.Thread(target=fn,daemon=True).start()
def frame(parent,bg=None,**kw):
    return tk.Frame(parent,bg=bg or parent['bg'],**kw)
def text(p,s,n=14,bold=False,fg=INK,**kw):
    return tk.Label(p,text=s,font=(FONT,-n,'bold' if bold else 'normal'),bg=p['bg'],fg=fg,anchor='w',
                    justify='left',bd=0,padx=0,pady=0,**kw)
def button(p,s,fn,strong=False):
    return tk.Button(p,text=s,command=fn,font=(FONT,-14,'bold'),fg=WHITE if strong else BLUE,
                     bg=BLUE if strong else LIGHT,activebackground='#CCD5FE',activeforeground=NAV,
                     relief='flat',bd=0,padx=15,pady=8,cursor='hand2')
def field(p,height=1):
    t=tk.Text(p,width=1,height=height,padx=12,pady=10,wrap='char',font=(FONT,-16),
              bg=BG,fg=INK,insertbackground=BLUE,relief='flat',undo=False)
    t.pack(fill='x',pady=(6,14));return t
def center(w,width,height):
    w.geometry('%dx%d+%d+%d'%(width,height,max(0,(w.winfo_screenwidth()-width)//2),max(0,(w.winfo_screenheight()-height)//2)))
def focus(w):
    w.deiconify();w.lift();w.attributes('-topmost',True);w.focus_force()
    w.after(250,lambda:w.attributes('-topmost',False) if w.winfo_exists() else None)
def tray_thread(events,tray):
    try:tray.init()
    except Exception:pass
    events.put(('tray',tray.visible))
    msg=d.w.MSG()
    while u.GetMessageW(c.byref(msg),None,0,0)>0:
        u.DispatchMessageW(c.byref(msg))
class App:
    def __init__(self,r,state,test=False):
        self.r=r;self.st=state;self.events=queue.Queue();self.tray=None
        self.shortcuts=sc.load(state.data);self.bindings=None;self.editor=None
        self.writer=None;self.popup=None;self.busy=False;self.item=None;self.status='等待检查';self.page=''
        self.updater=network.UpdateTask(self.events)
        self.start_check=None
        network.blocked=bool(state.data.get('offline',False))
        self.offline=tk.BooleanVar(r,value=network.blocked)
        if network.blocked:self.status=network.OFFLINE
        self.last=u.GetClipboardSequenceNumber();self.calibrating=False
        self.img=Image.open(HERE/'logo.png');self.icon=ImageTk.PhotoImage(self.img.resize((48,48),Image.Resampling.LANCZOS))
        r.iconbitmap(default=str(HERE/'logo.ico'));r.title('密笺 for Win');center(r,870,586);r.minsize(770,540)
        r.configure(bg=BG);r.protocol('WM_DELETE_WINDOW',self.minimize)
        side=frame(r,NAV,width=188);side.pack(side='left',fill='y');side.pack_propagate(False)
        brand=frame(side);brand.pack(fill='x',pady=(32,38),padx=22)
        tk.Label(brand,image=self.icon,bd=0,bg=NAV).pack(side='left')
        text(brand,'密笺',25,True,WHITE).pack(side='left',padx=12)
        self.nav={}
        for title,fn in [('收发首页',self.home),('通讯录',self.contacts),('我的名片',self.mycard),('设置与更新',self.settings)]:
            b=button(side,title,fn);b.configure(anchor='w',padx=19,pady=12);b.pack(fill='x',padx=14,pady=3);self.nav[title]=b
        text(side,'for Win   /   '+VERSION,13,False,'#BBC3FF').pack(side='bottom',anchor='w',padx=28,pady=(6,25))
        ex=button(side,'退出密笺',self.close);ex.configure(bg=NAV,fg='white');ex.pack(side='bottom',anchor='w',padx=12)
        self.net_button=tk.Checkbutton(side,text='禁止联网',variable=self.offline,command=self.set_network,
            bg=NAV,fg=WHITE,selectcolor=BLUE,activebackground=NAV,activeforeground=WHITE,
            font=(FONT,-15,'bold'),cursor='hand2',padx=6,pady=5)
        self.net_button.pack(side='bottom',anchor='w',padx=19,pady=(0,6))
        self.main=frame(r);self.main.pack(fill='both',expand=True,padx=30,pady=25)
        if not test:
            self.bindings=sc.Bindings(sc.NativeWindow(self.events),self.shortcuts)
        self.memo=self.toolbar=self.result=None
        self.global_bar=tk.BooleanVar(r,value=state.data.get('global_bar',False))
        self.home()
        if test:return
        if (self.st.book or '--startup' in sys.argv[1:]) and not self.bindings.missing():r.withdraw()
        self.toolbar=Toolbar(self)
        self.tray=Tray(self.events,HERE/'logo.ico')
        start(lambda:tray_thread(self.events,self.tray))
        r.after(30,self.tick)
        if not network.blocked and self.st.data.get('updates'):self.start_check=r.after(4200,self.auto_check)
    def minimize(self):
        if self.tray and self.tray.visible:self.r.withdraw()
        else:self.r.iconify()
    def close(self):
        self.updater.stop()
        if self.bindings:self.bindings.close()
        if self.tray:self.tray.stop()
        self.r.destroy()
    def copy(self,s):
        self.r.clipboard_clear();self.r.clipboard_append(s);self.r.update_idletasks()
        self.last=u.GetClipboardSequenceNumber()
    def clipboard_matches(self,token):
        return d.clipboard(notes.MAX_TEXT)==token
    def clear_result(self):
        if self.result:
            self.result.destroy()
            self.result=None
    def tick(self):
        self.r.after(35,self.tick)
        while not self.events.empty():
            kind,v=self.events.get()
            if kind=='tray' and not v:self.r.deiconify()
            if kind=='shortcut':
                v=self.bindings.action(v)
                if not v:continue
                if self.editor:
                    self.editor.accept(self.shortcuts[v])
                    continue
                kind='hot'
            if kind=='quit':self.close();return
            if kind=='open':
                if self.memo:self.memo.win.lift()
                else:focus(self.r)
            if kind=='identified':v[0].identified(v[1])
            if kind=='hot' and not self.calibrating and not self.r.grab_current():
                if self.writer and v!='B':continue
                if v=='T':self.calibrate()
                if v=='B':self.quick()
                if v=='C':self.decrypt()
                if v=='M':self.toggle_global_bar()
            if kind=='checked':
                generation,result=v
                if network.blocked or generation!=self.updater.generation:continue
                self.updater.stop()
                self.busy=False;self.status,self.item=result
                if self.page=='设置与更新':self.settings()
                if self.item and not self.r.winfo_viewable() and self.tray and self.tray.visible:
                    self.tray.updated(self.item[0]['version'])
                if self.item and self.r.winfo_viewable() and not self.r.grab_current() and not self.writer and mb.askyesno('发现新版','密笺 '+self.item[0]['version']+'\n'+self.item[0]['notes']+'\n\n更新包已验签。立即重启安装？',parent=self.r):self.install()
        count=u.GetClipboardSequenceNumber()
        if count!=self.last:
            self.last=count
            if self.st.data['auto'] and not self.writer and not self.r.grab_current() and d.foreground():
                s=d.clipboard()
                if s.startswith(('MJA1.','MJK1.')):self.decrypt(s,True)
    def layout(self,name,sub):
        self.page=name
        for b in self.main.winfo_children():b.destroy()
        for key,b in self.nav.items():b.configure(bg='#333A84' if name==key else NAV,fg=WHITE)
        text(self.main,name,27,True).pack(fill='x')
        text(self.main,sub,14,False,GRAY).pack(fill='x',pady=(4,18))
    def panel(self):
        box=frame(self.main,WHITE,padx=22,pady=17);box.pack(fill='x',pady=(0,14));return box
    def key_label(self,action):
        return sc.display(self.shortcuts[action])
    def edit_shortcuts(self):
        if self.editor:return focus(self.editor.win)
        if self.writer:return mb.showinfo('请先处理草稿','请关闭输入栏后再更改快捷键。',parent=self.r)
        self.editor=Editor(self)
    def configure_keys(self,values,repeat):
        sc.validate(values)
        def persist():
            account=dict(self.st.data,shortcuts=values.copy(),repeat_write=repeat)
            self.st._write(account)
            self.st.data=account
        if self.bindings:self.bindings.apply(values,persist)
        else:persist()
        self.shortcuts=values.copy()
        if self.page=='收发首页':self.home()
    def toggle_global_bar(self):
        enabled=not self.st.data.get('global_bar',False)
        account=dict(self.st.data,global_bar=enabled)
        try:self.st._write(account)
        except (OSError,ValueError):
            self.global_bar.set(not enabled)
            mb.showerror('切换失败','无法保存加密栏设置，请检查账户权限。',parent=self.r)
            return
        self.st.data=account
        self.global_bar.set(enabled)
        if self.toolbar:self.toolbar.refresh()
        if self.page=='收发首页':self.home()
    def personal(self,token=None):
        if self.memo:
            self.memo.win.lift()
            return
        if self.writer:
            self.writer.lift()
            return
        if self.popup and self.popup.winfo_exists():self.popup.destroy()
        self.clear_result()
        self.memo=NoteWindow(self,token)
    def home(self):
        self.layout('收发首页','开启全局加密栏后，邮件、浏览器等窗口上方也会显示「写信 / 读信」。')
        p=self.panel()
        row=frame(p);row.pack(fill='x')
        switch='关闭全局加密栏' if self.global_bar.get() else '开启全局加密栏'
        for title,action in [(switch,self.toggle_global_bar),('给自己',self.personal),('读剪贴板',self.decrypt),('添加联系人',self.add)]:
            button(row,title,action,action==self.toggle_global_bar).pack(side='left',padx=(0,7))
        text(p,'给自己写信时设置专用口令。换设备后，复制密文并点「读信」。',13,False,GRAY).pack(fill='x',pady=(10,0))
        p=self.panel()
        missing=self.bindings.missing() if self.bindings else []
        for key,title in sc.TITLES.items():
            row=frame(p);row.pack(fill='x',pady=3)
            text(row,title,16,True).pack(side='left',pady=3)
            label=self.key_label(key)+('  ·  已占用' if key in missing else '')
            badge=text(row,'   '+label+'   ',14,True,'#AD333B' if key in missing else BLUE,cursor='hand2')
            badge.configure(bg=LIGHT,pady=4);badge.pack(side='right')
            badge.bind('<Button-1>',lambda e:self.edit_shortcuts())
        tip='点状态栏「••• → 框选微信姓名」' if 'T' in missing or self.shortcuts['T']==sc.OFF else '按 '+self.key_label('T')+' 框选微信顶部姓名'
        text(p,('已记录姓名区域。重新设置请' if self.st.data['box'] else '首次在微信使用，请')+tip+'。',13,False,GRAY,wraplength=460).pack(fill='x',pady=(6,0))
        bar=frame(self.main);bar.pack(fill='x')
        for title,action in [('自定义快捷键',self.edit_shortcuts),('单机体验',self.demo)]:
            button(bar,title,action).pack(side='left',padx=(0,7))
        text(bar,'已保存 %d 位联系人'%len(self.st.book),13,False,GRAY).pack(side='right')
    def demo(self):
        self.decrypt(seal('明天下午三点见面。☕️',card(self.st.me),self.st.me))
    def contacts(self,selected=None):
        self.layout('通讯录','输入姓名、拼音、首字母或邮箱查找联系人。双击联系人即可写信。')
        row=frame(self.main);row.pack(fill='x',pady=(0,10))
        button(row,'＋ 添加联系人',self.add,True).pack(side='right')
        text(row,'共 %s 人'%len(self.st.book),16,True).pack(side='left')
        if not self.st.book:
            p=self.panel();text(p,'还没有联系人',18,True).pack(anchor='w')
            text(p,'请好友打开「我的名片」，把 MJC1. 开头的文字发给你。',14,False,GRAY).pack(anchor='w',pady=10);return
        results=self.panel()
        p=self.panel()
        details=text(p,'',14,True);details.pack(fill='x')
        hint=text(p,'',13,False,GRAY);hint.pack(fill='x',pady=(4,10))
        bar=frame(p);bar.pack(fill='x')
        def refresh(name):
            details.config(text='安全码    '+code(self.st.book[name]['card']) if name else '没有匹配的联系人，请换个关键词。')
            verified=name and self.st.book[name]['verified']
            verify.config(text='取消核对' if verified else '核对安全码')
            hint.config(text=('已与对方核对这张名片。更换公钥后需重新核对。' if verified else
                        '请与对方通话，对照其「我的名片」安全码。聊天次数不会改变核对状态。') if name else '')
            for b in bar.winfo_children():b.config(state='normal' if name else 'disabled')
        def who():return contacts.current()
        def change(remove=False):
            name=who();f=self.st.book[name]
            msg='删除后需重新添加此名片。' if remove else ('取消已核对标记？' if f['verified'] else '请当面或通话，让对方打开「我的名片」并读出安全码。\n\n'+code(f['card'])+'\n\n每组都相同吗？尚未核对或有任何不同，请选「否」。')
            if mb.askyesno(name,msg,parent=self.r,default='no'):
                if remove:
                    if self.st.last_recipient()==name:self.st.data.pop('last_recipient',None)
                    del self.st.book[name]
                else:f['verified']=not f['verified']
                self.st.save();self.contacts(name)
        for s,fn in [('写信',lambda:self.compose(who())),('核对安全码',change),('更新名片',lambda:self.update_card(who())),('编辑',lambda:self.add(who())),('删除',lambda:change(True))]:
            b=button(bar,s,fn,s=='写信')
            b.pack(side='left',padx=(0,8))
            if fn is change:verify=b
        contacts=ContactList(results,self.st.book,self.compose,refresh,selected)
    def find_contact(self,done):
        w,p=self.dialog('搜索联系人',540,428)
        w.grab_set()
        def finish(name=None):
            w.destroy()
            done(name)
        w.bind('<Escape>',lambda e:finish())
        w.protocol('WM_DELETE_WINDOW',finish)
        text(p,'按姓名、拼音、首字母或邮箱搜索',16,True).pack(fill='x',pady=(0,12))
        row=frame(p);row.pack(side='bottom',fill='x')
        confirm=button(row,'选择联系人',lambda:contacts.accept(),True)
        confirm.pack(side='right')
        button(row,'取消',finish).pack(side='right',padx=8)
        info=text(row,'',13,False,GRAY);info.pack(side='left')
        def refresh(name):
            confirm.config(state='normal' if name else 'disabled')
            info.config(text='双击或按回车选择' if name else '没有匹配的联系人')
        contacts=ContactList(p,self.st.book,finish,refresh,rows=9)
    def dialog(self,title,width,height):
        w=tk.Toplevel(self.r);w.title(title);w.configure(bg=WHITE);center(w,width,height)
        w.resizable(False,False);w.bind('<Escape>',lambda e:w.destroy())
        b=frame(w,WHITE,padx=24,pady=20);b.pack(fill='both',expand=True)
        focus(w);return w,b
    def add(self,old=None,done=None):
        w,p=self.dialog('编辑联系人' if old else '添加联系人',540,448);w.grab_set()
        def finish(name=None):
            w.destroy()
            if done:done(name)
            elif name:self.contacts(name)
        w.bind('<Escape>',lambda e:finish())
        w.protocol('WM_DELETE_WINDOW',finish)
        text(p,'姓名或备注（微信请填聊天顶部的完整名称）',15,True).pack(fill='x')
        name=field(p);name.focus_set()
        text(p,'电子邮箱（选填，仅用于查找联系人）',15,True).pack(fill='x')
        email=tk.Entry(p,font=(FONT,-16),bg=BG,fg=INK,bd=0,insertbackground=BLUE)
        email.pack(fill='x',ipady=7,pady=(6,14))
        if old:email.insert(0,self.st.book[old].get('email',''))
        text(p,'联系人的 X25519 公钥或密笺名片',15,True).pack(fill='x')
        token=field(p,3)
        if old:
            name.insert('1.0',old);token.insert('1.0',self.st.book[old]['card']);token.config(state='disabled')
        help_text='输入 Base64 公钥、64 位十六进制公钥或 MJC1. 名片。请勿输入私钥。'
        msg=text(p,help_text,13,False,GRAY,wraplength=482);msg.pack(fill='x')
        def preview(*args):
            if not token.edit_modified():return
            token.edit_modified(False)
            value=token.get('1.0','end-1c').strip()
            if not value:return msg.config(text=help_text,fg=GRAY)
            try:msg.config(text='安全码    '+code(value),fg=BLUE)
            except Exception:msg.config(text='请检查公钥或名片是否完整。',fg='#AD333B')
        token.bind('<<Modified>>',preview)
        def save():
            try:
                key=norm(name.get('1.0','end-1c'))
                if old:self.st.edit_contact(old,key,email.get())
                else:self.st.add(key,token.get('1.0','end-1c'),email.get())
            except Exception as e:
                msg.config(text=str(e) if '请' in str(e) or '名片' in str(e) else '保存失败，请检查备注、公钥格式与磁盘权限',fg='#AD333B')
                return
            finish(key)
        row=frame(p);row.pack(side='bottom',fill='x')
        button(row,'保存联系人',save,True).pack(side='right')
        button(row,'取消',finish).pack(side='right',padx=8)
        if not old:
            def paste_key():
                value=d.clipboard()
                if not value:return msg.config(text='剪贴板中没有公钥或名片',fg='#AD333B')
                token.delete('1.0','end');token.insert('1.0',value)
            button(row,'粘贴公钥',paste_key).pack(side='left')
    def mycard(self):
        self.layout('我的名片','把这张公开名片发给好友，让对方可以给你加密写信。')
        p=self.panel();token=card(self.st.me)
        qr=qrcode.make(token,box_size=5,border=4).get_image()
        self.qr=ImageTk.PhotoImage(qr);tk.Label(p,image=self.qr,bd=0,bg=WHITE).pack()
        text(p,'本机安全码    '+code(token),15,True).pack(anchor='center',pady=(4,14))
        bar=frame(p);bar.pack()
        b=button(bar,'复制我的名片',lambda:(self.copy(token),b.config(text='名片已复制')),True);b.pack(side='left')
        pub=encode(raw(self.st.me))
        k=button(bar,'复制我的公钥',lambda:(self.copy(pub),k.config(text='公钥已复制')))
        k.pack(side='left',padx=(8,0))
        button(bar,'重置密钥',self.reset_key).pack(side='left',padx=(8,0))
        if self.st.data.get('previous'):
            button(bar,'移除旧密钥',self.forget_old).pack(side='left',padx=(8,0))
        foot=frame(self.main);foot.pack(fill='x')
        button(foot,'密钥迁移',self.transfer).pack(side='left')
        text(foot,'换电脑时导出并导入，沿用原来的名片。',13,False,GRAY).pack(side='left',padx=12)
    def transfer(self):
        if self.writer or self.memo:return mb.showinfo('请先处理草稿','请先关闭输入栏或备忘录。',parent=self.r)
        Transfer(self)
    def reset_key(self):
        if self.writer:return mb.showinfo('请先处理草稿','请先关闭密笺输入栏。',parent=self.r)
        w,p=self.dialog('重置密钥',534,342);w.grab_set()
        text(p,'为这台电脑生成新名片',21,True).pack(fill='x')
        text(p,'通讯录和设置会保留。重置后，请把新名片发给好友，让对方更新并重新核对安全码。',15,False,INK,wraplength=475).pack(fill='x',pady=(10,12))
        keep=tk.BooleanVar(w,False)
        msg=text(p,'',14,False,'#AC3446',wraplength=475)
        def explain():
            msg.config(text=('会保留原私钥。若怀疑私钥泄露，请取消勾选。新密钥无法保护已经泄露的旧消息。'
                             if keep.get() else '将移除本机当前和所有历史私钥。以前收到的密文将无法再用密笺解密。此操作无法撤销。'))
        tk.Checkbutton(p,text='保留旧密钥，仅用来解密旧消息',variable=keep,bg=WHITE,fg=INK,
                       activebackground=WHITE,font=(FONT,-15,'bold'),command=explain).pack(anchor='w')
        explain();msg.pack(fill='x',pady=(7,14))
        row=frame(p);row.pack(side='bottom',fill='x')
        def commit():
            warning='旧密钥将保留在本机。' if keep.get() else '将移除全部旧密钥，旧密文将无法再读。'
            if not mb.askyesno('确认重置密钥？',warning+'\n\n确认生成新密钥并更换名片？',default='no',parent=w):return
            try:self.st.rotate(keep_old=keep.get())
            except ValueError as e:return mb.showwarning('无法重置',str(e),parent=w)
            except Exception:return mb.showerror('重置失败','未能保存新密钥，请检查磁盘和账户权限。',parent=w)
            if self.popup and self.popup.winfo_exists():self.popup.destroy()
            w.destroy();self.mycard()
            mb.showinfo('新名片已生成','请点「复制我的名片」，把新名片发给好友。请对方在通讯录中更新名片并通过电话或当面核对。',parent=self.r)
        action=button(row,'重置密钥',commit,True)
        action.config(bg='#AC3446');action.pack(side='right')
        button(row,'取消',w.destroy).pack(side='right',padx=10)
    def forget_old(self):
        if not mb.askyesno('移除全部旧密钥？','移除后，对应的旧消息将无法再解密。此操作无法撤销。\n当前名片和通讯录保持不变。',default='no',parent=self.r):return
        try:self.st.forget_previous()
        except Exception:return mb.showerror('移除失败','请检查磁盘和账户权限。',parent=self.r)
        if self.popup and self.popup.winfo_exists():self.popup.destroy()
        self.mycard()
    def update_card(self,name):
        w,p=self.dialog('更新联系人名片',540,320);w.grab_set()
        text(p,'更新「'+name+'」的名片',17,True,wraplength=480).pack(fill='x')
        text(p,'粘贴对方的新名片。保存后需重新核对安全码。',14,False,GRAY).pack(fill='x',pady=6)
        token=field(p,3);token.focus_set()
        msg=text(p,'请先通过电话或当面确认好友确实更换了密钥。',13,False,GRAY);msg.pack(fill='x')
        def save():
            try:
                new=self.st.replacement(name,token.get('1.0','end-1c'))
                old=self.st.book[name]['card']
                if not mb.askyesno('确定更换名片？','旧安全码\n'+code(old)+'\n\n新安全码\n'+code(new)+'\n\n更新后会清除已核对标记。',default='no',parent=w):return
                self.st.replace_card(name,new)
            except Exception:
                msg.config(text='未保存，请检查名片是否有效、重复或与原名片相同。',fg='#AD333B')
                return
            w.destroy();self.contacts(name)
        button(p,'检查新名片',save,True).pack(anchor='e',pady=12)
    def calibrate(self):
        if self.toolbar:self.toolbar.hide()
        h=d.foreground()
        if not h:return mb.showinfo('设置识别区域','请在微信聊天窗口使用状态栏或框选快捷键。')
        x,y,width,height,dpi=d.frame(h)
        height=min(height,round(165*dpi/96))
        w=tk.Toplevel(self.r);w.overrideredirect(True);w.attributes('-topmost',True);w.attributes('-alpha',.39)
        w.geometry(f'{width}x{height}+0+0')
        area=tk.Canvas(w,bg='#14218A',highlightthickness=0,cursor='crosshair');area.pack(fill='both',expand=True)
        w.update_idletasks()
        u.SetWindowPos(u.GetAncestor(w.winfo_id(),2),-1,x,y,width,height,0x40)
        area.create_text(width//2,height-17,text='框住微信顶部姓名这一行，给长名字留白   ·   Esc 取消',fill='white',font=(FONT,-17,'bold'))
        self.calibrating=True
        point=[]
        def close():
            w.destroy();self.calibrating=False;u.SetForegroundWindow(h)
        def draw(e):
            if point:
                area.delete('roi');area.create_rectangle(*point,e.x,e.y,outline='white',width=3,tags='roi')
        def finish(e):
            if not point:return
            a,b=point;rect=[max(0,min(a,e.x)),max(0,min(b,e.y)),min(width,max(a,e.x)),min(height,max(b,e.y)),dpi]
            close()
            if rect[2]-rect[0]<12 or rect[3]-rect[1]<10:return
            def inspect():
                try:
                    s=d.title(h,rect)
                    if mb.askyesno('确认标题区域','识别到「'+s+'」。这是微信顶部的完整姓名吗？\n确认后只保存区域坐标。'):
                        self.st.data['box']=rect;self.st.save()
                        if self.page=='收发首页':self.home()
                except Exception as err:mb.showwarning('未保存区域',str(err))
            self.r.after(290,inspect)
        area.bind('<ButtonPress-1>',lambda e:point.extend([e.x,e.y]))
        area.bind('<B1-Motion>',draw);area.bind('<ButtonRelease-1>',finish)
        w.bind('<Escape>',lambda e:close());w.focus_force();w.grab_set()
    def quick(self):
        if self.toolbar:self.toolbar.hide()
        if self.writer and self.writer.winfo_exists():
            if self.st.data.get('repeat_write',True) and self.writer.focus_displayof() and self.writer.focus_displayof().winfo_toplevel()==self.writer:self.submit()
            else:self.writer.lift()
            return
        self.write_to(d.foreground())
    def write_to(self,h):
        if self.writer:return self.writer.lift()
        if self.popup and self.popup.winfo_exists():self.popup.destroy()
        inputbar.InputBar(self,h)
    def compose(self,name):
        if self.writer:self.writer.lift();return
        inputbar.InputBar(self,name=name)
    def decrypt(self,s=None,quiet=False):
        if self.toolbar:self.toolbar.hide()
        content=s if s is not None else d.clipboard(notes.MAX_TEXT)
        if not quiet and content.startswith(notes.PREFIX):
            self.personal(content)
            return
        try:author,plain=self.st.decrypt(content)
        except Exception:
            if not quiet:mb.showwarning('未能解密','请复制完整的 MJN1. 备忘录，或发给本机的 MJA1. / MJK1. 密文。')
            return
        self.clear_result()
        if self.popup and self.popup.winfo_exists():self.popup.destroy()
        self.popup=inputbar.read_bar(self,author,plain,d.foreground())
    def auto_check(self):
        self.start_check=None
        if self.st.data.get('updates') and not network.blocked:self.check()
    def set_network(self):
        requested=self.offline.get()
        if requested:
            network.blocked=True
            if self.start_check:
                self.r.after_cancel(self.start_check)
                self.start_check=None
            self.updater.stop()
            self.busy=False
            self.item=None
            self.status=network.OFFLINE
        account=dict(self.st.data,offline=requested)
        try:
            self.st._write(account)
        except Exception:
            network.blocked=True
            self.offline.set(True)
            self.st.data['offline']=True
            mb.showerror('未能保存联网设置','本次运行已禁止联网。请检查磁盘和权限，下次启动前请确认设置已保存。',parent=self.r)
        else:
            self.st.data=account
            network.blocked=requested
            self.status=network.OFFLINE if requested else '等待检查'
        if self.page=='设置与更新':self.settings()
    def settings(self):
        self.layout('设置与更新','密笺 Windows  '+VERSION+'    ·    公开测试通道')
        p=self.panel()
        def toggle(title,key):
            var=tk.BooleanVar(value=self.st.data[key])
            def save():
                self.st.data[key]=var.get();self.st.save()
            b=tk.Checkbutton(p,text=title,bg=WHITE,fg=INK,font=(FONT,-15,'bold'),variable=var,command=save,activebackground=WHITE)
            b.pack(anchor='w',pady=1)
        edit=button(p,'自定义快捷键',self.edit_shortcuts)
        edit.place(relx=1.0,y=0,anchor='ne')
        self.st.data.setdefault('toolbar',True)
        try:started=startup.enabled()
        except OSError:started=None
        self.startup_var=tk.BooleanVar(p,value=bool(started))
        def change_startup():
            try:startup.set_enabled(self.startup_var.get())
            except (OSError,ValueError) as err:
                self.startup_var.set(not self.startup_var.get())
                mb.showerror('未修改开机自启',str(err) if isinstance(err,ValueError) else '请检查 Windows 启动应用设置和账户权限。',parent=self.r)
        cb=tk.Checkbutton(p,text='开机自启 · 登录后在托盘运行' if started is not None else '开机自启 · 暂时无法读取',
                 variable=self.startup_var,command=change_startup,bg=WHITE,fg=INK,activebackground=WHITE,
                 state='normal' if started is not None else 'disabled',font=(FONT,-15,'bold'))
        cb.pack(anchor='w',pady=1)
        toggle('在微信显示密笺状态栏','toolbar')
        tk.Checkbutton(p,text='全局加密栏 · 在微信以外的应用显示',variable=self.global_bar,
                       command=self.toggle_global_bar,bg=WHITE,fg=INK,activebackground=WHITE,
                       font=(FONT,-15,'bold')).pack(anchor='w',pady=1)
        toggle('微信在前台时，复制密文自动读信','auto')
        text(p,'开启后会检查微信在前台时变化的文本剪贴板。共享屏幕时建议关闭。',13,False,GRAY,wraplength=515).pack(fill='x',pady=4)
        if network.blocked:
            p=self.panel()
            text(p,'已禁止联网',18,True,BLUE).pack(fill='x')
            text(p,'已停止在线更新。启动时不会检查，也不能手动检查或安装在线更新。\n本地收发、备忘录和密钥迁移仍可使用。',14,False,GRAY,wraplength=480).pack(fill='x',pady=10)
            text(p,'取消勾选左侧「禁止联网」可恢复。',14,True).pack(fill='x')
            return
        toggle('启动时检查更新','updates')
        p=self.panel();text(p,'在线更新',18,True).pack(fill='x')
        text(p,self.status,14,False,BLUE,wraplength=470).pack(fill='x',pady=6)
        text(p,'从 GitHub 下载并校验签名，更新会保留身份和通讯录。',14,False,GRAY).pack(fill='x')
        b=button(p,'安装并重启' if self.item else '检查更新',self.install if self.item else lambda:self.check(True),True)
        b.pack(anchor='w',pady=(15,0))
        if self.busy:b.config(state='disabled')
    def check(self,force=False):
        if self.busy or network.blocked or self.offline.get():return
        if self.start_check:
            self.r.after_cancel(self.start_check)
            self.start_check=None
        self.busy=True;self.status='正在检查并验证版本…'
        try:self.updater.start(VERSION)
        except Exception:
            self.busy=False
            self.status='无法启动更新检查，请稍后重试'
        if self.page=='设置与更新':self.settings()
    def install(self):
        if self.memo or network.blocked or self.offline.get() or not self.item:return
        if self.writer and self.writer.winfo_exists():
            mb.showinfo('请先完成写信','更新会重启密笺，请先处理草稿。');return
        try:upgrade.install(self.item);self.close()
        except Exception as e:mb.showwarning('更新失败',str(e))
def main():
    u.SetProcessDPIAware()
    if sys.argv[1:2]==['--replace']:
        try:upgrade.replace(sys.argv[2])
        except Exception:mb.showerror('更新中断','无法完成替换，旧版仍可使用。请从项目主页下载新版。')
        return
    if sys.argv[1:2]==['--selftest']:
        import checks
        checks.run();return
    c.windll.kernel32.CreateMutexW(None,True,'Local\\MiJianDesktop')
    if c.windll.kernel32.GetLastError()==183:
        if '--startup' not in sys.argv[1:]:u.MessageBoxW(None,'密笺正在运行，请从任务栏托盘打开。','密笺',64)
        return
    r=tk.Tk()
    try:st=State()
    except Exception:
        mb.showerror('身份不可用','请使用原 Windows 账号打开，勿删除本机数据。',parent=r);r.destroy();return
    sys.addaudithook(network.guard)
    app=App(r,st);r.mainloop()
if __name__=='__main__':main()
