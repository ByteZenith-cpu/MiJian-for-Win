import sys,os,ctypes as c,threading,queue,time,asyncio,tempfile,json
from pathlib import Path
import tkinter as tk
from tkinter import messagebox as mb
from PIL import Image,ImageTk
import qrcode
from tray import Tray
from core import State,card,code,match,seal,need,public,norm
import desktop as d
import upgrade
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
def shortcut_thread(events,tray):
    try:tray.init()
    except Exception:pass
    active=d.hotkeys()
    events.put(('keys',active))
    msg=d.w.MSG()
    while u.GetMessageW(c.byref(msg),None,0,0)>0:
        if msg.message==0x312 and 200<=msg.wParam<=202:
            events.put(('hot','BCT'[msg.wParam-200]))
        else:u.DispatchMessageW(c.byref(msg))
class App:
    def __init__(self,r,state,test=False):
        self.r=r;self.st=state;self.events=queue.Queue();self.keys={};self.tray=None
        self.writer=None;self.popup=None;self.busy=False;self.item=None;self.status='等待检查';self.page=''
        self.last=u.GetClipboardSequenceNumber();self.calibrating=False
        self.img=Image.open(HERE/'logo.png');self.icon=ImageTk.PhotoImage(self.img.resize((48,48),Image.Resampling.LANCZOS))
        r.iconbitmap(default=str(HERE/'logo.ico'));r.title('密笺 for Win');center(r,870,586);r.minsize(770,540)
        r.configure(bg=BG);r.protocol('WM_DELETE_WINDOW',self.minimize)
        side=frame(r,NAV,width=188);side.pack(side='left',fill='y');side.pack_propagate(False)
        brand=frame(side);brand.pack(fill='x',pady=(32,38),padx=22)
        tk.Label(brand,image=self.icon,bd=0,bg=NAV).pack(side='left')
        text(brand,'密笺',25,True,WHITE).pack(side='left',padx=12)
        self.nav={}
        for title,fn in [('微信收发',self.home),('通讯录',self.contacts),('我的名片',self.mycard),('设置与更新',self.settings)]:
            b=button(side,title,fn);b.configure(anchor='w',padx=19,pady=12);b.pack(fill='x',padx=14,pady=3);self.nav[title]=b
        text(side,'for Win   /   '+VERSION,13,False,'#BBC3FF').pack(side='bottom',anchor='w',padx=28,pady=(6,25))
        ex=button(side,'退出密笺',self.close);ex.configure(bg=NAV,fg='white');ex.pack(side='bottom',anchor='w',padx=12)
        self.main=frame(r);self.main.pack(fill='both',expand=True,padx=30,pady=25)
        self.home()
        if test:return
        self.tray=Tray(self.events,HERE/'logo.ico')
        start(lambda:shortcut_thread(self.events,self.tray))
        r.after(80,self.tick)
        if self.st.data.get('updates'):r.after(4200,self.check)
    def minimize(self):
        if self.tray and self.tray.visible:self.r.withdraw()
        else:self.r.iconify()
    def close(self):
        if self.tray:self.tray.stop()
        self.r.destroy()
    def copy(self,s):
        self.r.clipboard_clear();self.r.clipboard_append(s);self.r.update_idletasks()
        self.last=u.GetClipboardSequenceNumber()
    def tick(self):
        self.r.after(100,self.tick)
        while not self.events.empty():
            kind,v=self.events.get()
            if kind=='keys':
                self.keys=v
                if self.page=='微信收发':self.home()
            if kind=='quit':self.close();return
            if kind=='open':focus(self.r)
            if kind=='hot' and not self.calibrating:
                if v=='T':self.calibrate()
                if v=='B':self.quick()
                if v=='C':self.decrypt()
            if kind=='checked':
                self.busy=False;self.status,self.item=v
                if self.page=='设置与更新':self.settings()
                if self.item and not (self.writer and self.writer.winfo_exists()) and mb.askyesno('发现新版','密笺 '+self.item[0]['version']+'\n'+self.item[0]['notes']+'\n\n更新包已验签。立即重启安装？',parent=self.r):self.install()
        count=u.GetClipboardSequenceNumber()
        if count!=self.last:
            self.last=count
            if self.st.data['auto'] and d.foreground():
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
    def home(self):
        self.layout('微信收发','先点微信聊天输入框，再用快捷键。消息只在密笺的独立窗口里编辑。')
        p=self.panel()
        for key,title,fn in [('T','框选微信顶部姓名','cal'),('B','识别联系人并写信','write'),('C','解密刚复制的消息','read')]:
            row=frame(p);row.pack(fill='x',pady=6)
            text(row,title,16,True).pack(side='left',pady=5)
            label='已被占用' if self.keys.get(key)==False else 'Ctrl  +  Alt  +  '+key
            badge=text(row,'   '+label+'   ',14,True,BLUE);badge.configure(bg=LIGHT,pady=6);badge.pack(side='right')
        p=self.panel()
        text(p,'已记录姓名区域' if self.st.data['box'] else '首次使用，先设置识别区域',17,True).pack(fill='x')
        text(p,'在微信中按 Ctrl + Alt + T，拖框覆盖姓名所在的一行。\n只保存坐标。换布局或显示缩放后，请重新框选。',14,False,GRAY).pack(fill='x',pady=(6,13))
        bar=frame(p);bar.pack(fill='x')
        for title,action in [('添加联系人',self.add),('手动写信',self.contacts),('读剪贴板',self.decrypt),('单机体验',self.demo)]:
            button(bar,title,action,title=='添加联系人').pack(side='left',padx=(0,7))
        text(self.main,'已保存 %d 位联系人    ·    关闭窗口后在托盘运行'%len(self.st.book),13,False,GRAY).pack(fill='x')
    def demo(self):
        self.decrypt(seal('明天下午三点见面。☕️',card(self.st.me),self.st.me))
    def contacts(self):
        self.layout('通讯录','姓名请填微信聊天顶部的完整备注。不要给不同的人使用同一个备注。')
        row=frame(self.main);row.pack(fill='x',pady=(0,12))
        button(row,'＋ 添加联系人',self.add,True).pack(side='right')
        text(row,'共 %s 人'%len(self.st.book),16,True).pack(side='left')
        names=sorted(self.st.book)
        if not names:
            p=self.panel();text(p,'还没有联系人',18,True).pack(anchor='w')
            text(p,'请好友打开「我的名片」，把 MJC1. 开头的文字发给你。',14,False,GRAY).pack(anchor='w',pady=10);return
        p=self.panel()
        box=tk.Listbox(p,height=7,font=(FONT,-16),relief='flat',bg=WHITE,fg=INK,highlightthickness=0,
            selectbackground=LIGHT,selectforeground=BLUE,activestyle='none',exportselection=0)
        scroll=tk.Scrollbar(p,command=box.yview);scroll.pack(side='right',fill='y');box.config(yscrollcommand=scroll.set)
        box.pack(fill='x')
        for name in names:box.insert('end','  '+name+('     ·   已核对' if self.st.book[name]['verified'] else '     ·   待核对'))
        box.selection_set(0)
        p=self.panel()
        details=text(p,'',14,True);details.pack(fill='x',pady=(0,12))
        def who():return names[box.curselection()[0]]
        def refresh(*a):details.config(text='安全码    '+code(self.st.book[who()]['card']))
        def change(remove=False):
            name=who();f=self.st.book[name]
            msg='删除后需重新添加此名片。' if remove else ('取消已核对标记？' if f['verified'] else '请当面或通话核对对方名片上的安全码。\n\n'+code(f['card'])+'\n\n是否逐组一致？')
            if mb.askyesno(name,msg,parent=self.r):
                if remove:del self.st.book[name]
                else:f['verified']=not f['verified']
                self.st.save();self.contacts()
        refresh();box.bind('<<ListboxSelect>>',refresh)
        bar=frame(p);bar.pack(fill='x')
        for s,fn in [('写信',lambda:self.compose(who())),('核对 / 取消核对',change),('修改备注',lambda:self.add(who())),('删除',lambda:change(True))]:
            button(bar,s,fn,s=='写信').pack(side='left',padx=(0,8))
    def dialog(self,title,width,height):
        w=tk.Toplevel(self.r);w.title(title);w.configure(bg=WHITE);center(w,width,height)
        w.resizable(False,False);w.bind('<Escape>',lambda e:w.destroy())
        b=frame(w,WHITE,padx=24,pady=20);b.pack(fill='both',expand=True)
        focus(w);return w,b
    def add(self,old=None):
        w,p=self.dialog('修改备注' if old else '添加联系人',540,370);w.grab_set()
        text(p,'微信聊天顶部的姓名或备注',15,True).pack(fill='x')
        name=field(p);name.focus_set()
        text(p,'对方的名片或 X25519 公钥',15,True).pack(fill='x')
        token=field(p,3)
        if old:
            name.insert('1.0',old);token.insert('1.0',self.st.book[old]['card']);token.config(state='disabled')
        msg=text(p,'支持 MJC1. 名片、Base64 或 64 位十六进制。',13,False,GRAY);msg.pack(fill='x')
        def save():
            try:
                key=norm(name.get('1.0','end-1c'))
                if old:
                    need(key and len(key)<=48 and '\n' not in key and (key==old or key not in self.st.book),'请填写唯一且有效的备注')
                    self.st.book[key]=self.st.book.pop(old);self.st.save()
                else:self.st.add(key,token.get('1.0','end-1c'))
                w.destroy();self.contacts()
            except Exception as e:msg.config(text=str(e) if '请' in str(e) or '名片' in str(e) else '请检查备注和公钥格式',fg='#AD333B')
        button(p,'保存联系人',save,True).pack(anchor='e',pady=12)
    def mycard(self):
        self.layout('我的名片','把这张公开名片发给好友，让对方可以给你加密写信。')
        p=self.panel();token=card(self.st.me)
        qr=qrcode.make(token,box_size=5,border=4).get_image()
        self.qr=ImageTk.PhotoImage(qr);tk.Label(p,image=self.qr,bd=0,bg=WHITE).pack()
        text(p,'本机安全码    '+code(token),15,True).pack(anchor='center',pady=(4,14))
        b=button(p,'复制我的名片',lambda:(self.copy(token),b.config(text='名片已复制')),True);b.pack()
        text(self.main,'私钥由当前 Windows 用户保护。更换设备或用户后，请重新交换名片。',13,False,GRAY).pack(anchor='w')
    def calibrate(self):
        h=d.foreground()
        if not h:return mb.showinfo('设置识别区域','请在微信聊天窗口按 Ctrl + Alt + T。')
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
                        if self.page=='微信收发':self.home()
                except Exception as err:mb.showwarning('未保存区域',str(err))
            self.r.after(290,inspect)
        area.bind('<ButtonPress-1>',lambda e:point.extend([e.x,e.y]))
        area.bind('<B1-Motion>',draw);area.bind('<ButtonRelease-1>',finish)
        w.bind('<Escape>',lambda e:close());w.focus_force();w.grab_set()
    def quick(self):
        if self.writer and self.writer.winfo_exists():
            if self.writer.focus_displayof() and self.writer.focus_displayof().winfo_toplevel()==self.writer:self.submit()
            else:focus(self.writer)
            return
        h=d.foreground()
        if not h:focus(self.r);self.contacts();return
        try:
            s=d.title(h,self.st.data['box'])
            name=match(s,self.st.book)
            need(name,'识别到「'+s+'」，通讯录中没有唯一匹配。请先添加或更正备注。')
            self.compose(name,h)
        except Exception as e:
            focus(self.r);self.contacts();mb.showinfo('未选择收件人',str(e),parent=self.r)
    def compose(self,name,h=None):
        if self.writer and self.writer.winfo_exists():focus(self.writer);return
        f=self.st.book[name];token=f['card']
        auto=bool(h and f['verified'])
        w,p=self.dialog('密笺 · 写信',556,337);self.writer=w
        text(p,'写给  '+name,20,True,wraplength=500).pack(fill='x')
        text(p,('已核对' if f['verified'] else '待核对')+'    '+code(token)[:14]+'    ·    '+('填入前再次识别' if auto else '仅复制密文'),13,False,GRAY).pack(fill='x',pady=(6,4))
        draft=field(p,5);draft.focus_force()
        row=frame(p);row.pack(fill='x')
        status=text(row,'0 / 1200 字节',13,False,GRAY);status.pack(side='left')
        draft.bind('<KeyRelease>',lambda e:status.config(text=str(len(draft.get('1.0','end-1c').encode()))+' / 1200 字节'))
        def send(*args):
            try:
                need(self.st.book.get(name,{}).get('card')==token,'联系人已变更，请重新写信')
                cipher=seal(draft.get('1.0','end-1c'),token,self.st.me)
            except Exception as e:
                mb.showwarning('未加密',str(e),parent=w);return 'break'
            draft.delete('1.0','end');w.destroy();self.writer=None
            self.copy(cipher)
            if auto and f['verified']:
                u.SetForegroundWindow(h)
                def insert():
                    try:
                        need(match(d.title(h,self.st.data['box']),self.st.book)==name,'聊天对象变化')
                        need(d.clipboard()==cipher,'剪贴板已变化')
                        d.paste(h)
                    except Exception:mb.showinfo('未自动填入','窗口、标题或剪贴板发生了变化。请核对收件人和密文后手动粘贴。')
                self.r.after(380,insert)
            elif h:
                u.SetForegroundWindow(h)
            else:mb.showinfo('密文已复制','请到对应聊天粘贴，核对收件人后发送。',parent=self.r)
            return 'break'
        button(row,('加密填入' if auto else '加密复制')+'   Ctrl + Enter',send,True).pack(side='right')
        self.submit=send;draft.bind('<Control-Return>',send)
        w.after(180000,lambda:w.destroy() if w.winfo_exists() else None)
    def decrypt(self,s=None,quiet=False):
        try:author,plain=self.st.decrypt(s if s is not None else d.clipboard())
        except Exception:
            if not quiet:mb.showwarning('未能解密','请先完整复制发给本机的 MJA1. 或 MJK1. 密文。')
            return
        if self.popup and self.popup.winfo_exists():self.popup.destroy()
        w,p=self.dialog('密笺 · 读信',510,282);self.popup=w
        text(p,author,16,True,BLUE).pack(fill='x')
        t=field(p,5);t.insert('1.0',plain);t.configure(state='disabled',exportselection=False)
        t.bind('<<Copy>>',lambda e:'break')
        text(p,'15 秒后隐藏    ·    Esc 关闭',13,False,GRAY).pack(side='left')
        button(p,'立即隐藏',w.destroy).pack(side='right')
        w.after(15000,w.destroy)
    def settings(self):
        self.layout('设置与更新','密笺 Windows  '+VERSION+'    ·    公开测试通道')
        p=self.panel()
        def toggle(title,key):
            var=tk.BooleanVar(value=self.st.data[key])
            def save():
                self.st.data[key]=var.get();self.st.save()
            b=tk.Checkbutton(p,text=title,bg=WHITE,fg=INK,font=(FONT,-15,'bold'),variable=var,command=save,activebackground=WHITE)
            b.pack(anchor='w',pady=4)
        toggle('微信在前台时，复制密文自动读信','auto')
        text(p,'开启后会检查微信在前台时变化的文本剪贴板。共享屏幕时建议关闭。',13,False,GRAY,wraplength=515).pack(fill='x',pady=4)
        toggle('启动时检查更新','updates')
        p=self.panel();text(p,'在线更新',18,True).pack(fill='x')
        text(p,self.status,14,False,BLUE,wraplength=500).pack(fill='x',pady=10)
        text(p,'从 GitHub 下载更新，校验签名后再安装。\n更新不会替换本机身份和通讯录。',14,False,GRAY).pack(fill='x')
        b=button(p,'安装并重启' if self.item else '检查更新',self.install if self.item else lambda:self.check(True),True)
        b.pack(anchor='w',pady=(15,0))
        if self.busy:b.config(state='disabled')
    def check(self,force=False):
        if self.busy:return
        self.busy=True;self.status='正在检查并验证版本…'
        if self.page=='设置与更新':self.settings()
        def work():
            try:
                item=upgrade.check(force=force)
                status='已是最新版本  '+VERSION if not item else '新版 '+item[0]['version']+'  ·  '+item[0]['notes']
            except Exception as e:status=str(e) if isinstance(e,ValueError) else '网络连接失败，请稍后重试';item=None
            self.events.put(('checked',(status,item)))
        start(work)
    def install(self):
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
        u.MessageBoxW(None,'密笺正在运行，请从任务栏托盘打开。','密笺',64);return
    r=tk.Tk()
    try:st=State()
    except Exception:
        mb.showerror('身份不可用','请使用原 Windows 账号打开，勿删除本机数据。',parent=r);r.destroy();return
    app=App(r,st);r.mainloop()
if __name__=='__main__':main()
