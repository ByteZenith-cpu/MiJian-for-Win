"""User-pinned non-activating controls for any application."""
import tkinter as tk
from PIL import Image, ImageTk
import desktop as d
from inputbar import BLUE,WHITE,INK,GRAY,FONT

class PinnedBar:
    WIDTH,HEIGHT=316,46
    def __init__(self,app):
        self.app=app
        self.drag=None
        w=self.win=tk.Toplevel(app.r,bg=WHITE)
        w.withdraw()
        w.overrideredirect(True)
        w.attributes('-topmost',True)
        cv=self.canvas=tk.Canvas(w,width=self.WIDTH,height=self.HEIGHT,bd=0,bg=WHITE,highlightthickness=0)
        cv.pack()
        cv.create_rectangle(0,0,self.WIDTH-1,self.HEIGHT-1,outline='#AAB4EA')
        self.icon=ImageTk.PhotoImage(app.img.resize((29,29),Image.Resampling.LANCZOS))
        cv.create_image(23,23,image=self.icon)
        cv.create_text(61,23,text='置顶',fill=GRAY,font=(FONT,-12))
        cv.create_line(85,12,85,34,fill='#DEE2F6')
        cv.create_line(276,12,276,34,fill='#DEE2F6')
        self.actions=[]
        for x,size,label,fn in [(117,27,'写信',app.quick),(174,26,'读信',app.decrypt),
                                (237,34,'给自己',app.personal),(295,16,'×',app.toggle_pin)]:
            box=cv.create_rectangle(x-size,6,x+size,40,fill=WHITE,width=0)
            cv.create_text(x,23,text=label,font=(FONT,-14 if label!='×' else -19,'bold'),
                           fill=BLUE if label in ('写信','给自己') else INK)
            self.actions.append((x,size,box,fn))
        cv.bind('<ButtonPress-1>',self.press)
        cv.bind('<B1-Motion>',self.move)
        cv.bind('<ButtonRelease-1>',self.release)
        cv.bind('<Motion>',self.hover)
        cv.bind('<Leave>',lambda e:self.hover(None))
        w.update_idletasks()
        self.hwnd=d.w.HWND(d.u.GetAncestor(w.winfo_id(),2))
        flags=d.u.GetWindowLongW(self.hwnd,-20)
        d.u.SetWindowLongW(self.hwnd,-20,flags|0x08000080)
        _,bounds=d.input_anchor()
        self.position(bounds[2]-self.WIDTH-32,bounds[3]-self.HEIGHT-88,bounds)
        w.deiconify()
        w.update_idletasks()
        self.raise_bar()

    def raise_bar(self):
        d.u.SetWindowPos(self.hwnd,-1,0,0,0,0,0x13)

    def position(self,x,y,bounds):
        left,top,right,bottom=bounds
        x=max(left,min(x,right-self.WIDTH))
        y=max(top,min(y,bottom-self.HEIGHT))
        self.win.geometry(f'{self.WIDTH}x{self.HEIGHT}+{x}+{y}')
        d.u.SetWindowPos(self.hwnd,-1,x,y,self.WIDTH,self.HEIGHT,0x10)

    def hover(self,e):
        x=e.x if e else -1
        self.canvas.config(cursor='fleur' if x<85 else 'hand2')
        for center,width,item,_ in self.actions:
            self.canvas.itemconfig(item,fill='#E9ECFF' if abs(x-center)<width else WHITE)

    def press(self,e):
        if e.x<85:self.drag=(e.x,e.y)

    def move(self,e):
        if self.drag:
            self.position(e.x_root-self.drag[0],e.y_root-self.drag[1],d.input_anchor()[1])

    def release(self,e):
        if self.drag:
            self.drag=None
            return
        if not 0<=e.y<self.HEIGHT:return
        for center,width,_,action in self.actions:
            if abs(e.x-center)<width:
                if self.app.writer:
                    self.app.writer.lift()
                    return
                self.win.after_idle(action)
                return
