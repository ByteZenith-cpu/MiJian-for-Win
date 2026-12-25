"""A non-activating bar anchored to WeChat or the active monitor's work area."""
import tkinter as tk
from PIL import Image, ImageTk
import desktop as d
from inputbar import BLUE,INK,WHITE,FONT

def toolbar_position(box,offset):
    x,y,width,height,dpi=box
    right,bottom=offset
    return x+max(0,min(width-202,width-202-right)),y+max(0,min(height-42,height-42-bottom))

def global_box():
    left,top,right,bottom=d.active_work_area()
    return left,top,right-left,bottom-top,96

class Toolbar:
    def __init__(self,app):
        self.app=app
        self.target=None
        self.drag=None
        self.point=None
        self.offsets={'toolbar_pos':app.st.data.get('toolbar_pos',[20,82]),
                      'global_pos':app.st.data.get('global_pos',[32,88])}
        w=self.win=tk.Toplevel(app.r)
        w.withdraw()
        w.overrideredirect(True)
        w.attributes('-topmost',True)
        w.geometry('202x42')
        canvas=self.canvas=tk.Canvas(w,width=202,height=42,bg=WHITE,bd=0,highlightthickness=0)
        canvas.pack()
        self.icon=ImageTk.PhotoImage(app.img.resize((28,28),Image.Resampling.LANCZOS))
        canvas.create_rectangle(0,0,201,41,outline='#B7BFE5')
        canvas.create_image(22,21,image=self.icon)
        canvas.create_line(153,11,153,31,fill='#DDE1F5')
        self.buttons=[]
        for x,title in [(68,'写信'),(123,'读信'),(177,'•••')]:
            rect=canvas.create_rectangle(x-24,6,x+24,36,fill=WHITE,width=0)
            canvas.create_text(x,21,text=title,font=(FONT,-14,'bold'),fill=BLUE if x==68 else INK)
            self.buttons.append((x,rect))
        canvas.bind('<Motion>',self.hover)
        canvas.bind('<Leave>',lambda e:self.hover(None))
        canvas.bind('<Button-1>',self.press)
        canvas.bind('<B1-Motion>',self.move)
        canvas.bind('<ButtonRelease-1>',self.release)
        canvas.bind('<Button-3>',self.menu)
        w.update_idletasks()
        self.hwnd=d.w.HWND(d.u.GetAncestor(w.winfo_id(),2))
        style=d.u.GetWindowLongW(self.hwnd,-20)
        d.u.SetWindowLongW(self.hwnd,-20,style|0x08000080) # WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW
        app.r.after(200,self.poll)

    def hide(self):
        if self.point is not None:
            self.win.withdraw()
            self.target=self.point=self.drag=None

    def poll(self):
        self.app.r.after(200,self.poll)
        self.refresh()

    def refresh(self):
        a=self.app
        if a.memo or a.writer or a.calibrating or self.win.grab_current():
            self.hide()
            return
        if self.drag:return
        h=d.foreground()
        if not h:
            if a.global_bar.get():self.show(None,global_box())
            else:self.hide()
            return
        if not a.st.data.get('toolbar',True):
            self.hide()
            return
        try:
            box=d.frame(h)
            if box[2]<340 or box[3]<250:
                self.hide()
                return
            self.show(h,box)
        except ValueError:self.hide()

    def show(self,h,box):
        pt=toolbar_position(box,self.offsets['toolbar_pos' if h else 'global_pos'])
        if self.target==h and self.point==pt:return
        self.target,self.point=h,pt
        self.win.geometry('202x42+%d+%d'%pt)
        if not self.win.winfo_viewable():self.win.deiconify()
        d.u.SetWindowPos(self.hwnd,-1,*pt,202,42,0x10)

    def hover(self,e):
        x=e.x if e else -100
        self.canvas.config(cursor='fleur' if x<42 else 'hand2')
        for center,rect in self.buttons:
            self.canvas.itemconfigure(rect,fill='#EBEEFF' if abs(center-x)<25 else WHITE)

    def press(self,e):
        if self.point is None:return
        if e.x<42:
            self.drag=(e.x,e.y)
        elif e.x<153:
            h=self.target
            # Never route a click to a different session after switching windows.
            if d.foreground()!=h:return
            self.hide()
            if e.x<96:self.app.write_to(h)
            else:self.app.decrypt()
        else:self.menu(e)

    def move(self,e):
        if not self.drag:return
        try:box=d.frame(self.target) if self.target else global_box()
        except ValueError:return self.hide()
        x,y,width,height,_=box
        key='toolbar_pos' if self.target else 'global_pos'
        self.offsets[key]=[max(0,min(width-202,x+width-202-e.x_root+self.drag[0])),
                           max(0,min(height-42,y+height-42-e.y_root+self.drag[1]))]
        self.show(self.target,box)

    def release(self,e):
        if self.drag:
            self.drag=None
            key='toolbar_pos' if self.target else 'global_pos'
            self.app.st.data[key]=self.offsets[key]
            self.app.st.save()

    def menu(self,e):
        a=self.app
        popup=tk.Menu(self.win,tearoff=False,font=(FONT,-14))
        def open_page(fn):
            self.hide()
            a.r.deiconify()
            a.r.lift()
            a.r.focus_force()
            fn()
        def disable():
            a.st.data['toolbar']=False
            a.st.save()
            self.hide()
            if a.page=='设置与更新':a.settings()
        target=self.target
        def calibrate():
            self.hide()
            if target and d.foreground()==target:a.calibrate()
        popup.add_command(label='关闭全局加密栏' if a.global_bar.get() else '开启全局加密栏',
                          command=lambda:a.r.after_idle(a.toggle_global_bar))
        if target:popup.add_command(label='框选微信姓名',command=lambda:a.r.after_idle(calibrate))
        popup.add_command(label='给自己',command=lambda:a.r.after_idle(a.personal))
        popup.add_command(label='密钥迁移',command=lambda:a.r.after_idle(open_page,a.transfer))
        for title,fn in [('＋ 添加联系人',a.add),('通讯录',a.contacts),('我的名片',a.mycard),('重置密钥…',a.reset_key),('自定义快捷键',a.edit_shortcuts),('设置与更新',a.settings)]:
            popup.add_command(label=title,command=lambda f=fn:a.r.after_idle(open_page,f))
        if target:
            popup.add_separator()
            popup.add_command(label='隐藏微信状态栏',command=disable)
        try:popup.tk_popup(e.x_root,e.y_root)
        finally:
            popup.grab_release()
            popup.destroy()
