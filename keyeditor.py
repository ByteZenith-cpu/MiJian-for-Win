"""Shortcut preferences. Capture keys only while the user is editing a row."""
import tkinter as tk
from tkinter import ttk
import shortcuts as sc

BLUE='#2527BA'
GRAY='#53617A'
INK='#171E38'
WHITE='#FFFFFF'
LIGHT='#E9ECFF'
FONT='Microsoft YaHei UI'

class Editor:
    def __init__(self,app):
        self.app=app
        self.recording=None
        self.rows={}
        self.win,p=app.dialog('自定义快捷键',604,526)
        self.win.grab_set()
        self.win.bind('<Escape>',self.escape)
        self.win.protocol('WM_DELETE_WINDOW',self.close)
        self.win.bind('<KeyPress>',self.capture)
        def label(parent,title,size=14,color=INK,bold=False):
            return tk.Label(parent,text=title,font=(FONT,-size,'bold' if bold else 'normal'),
                            fg=color,bg=WHITE,anchor='w',justify='left',padx=0,pady=0)
        def button(parent,title,fn,primary=False):
            return tk.Button(parent,text=title,command=fn,font=(FONT,-14,'bold'),relief='flat',bd=0,
                             fg=WHITE if primary else BLUE,bg=BLUE if primary else LIGHT,
                             padx=14,pady=6,cursor='hand2',activebackground='#CCD5FE')
        label(p,'自定义快捷键',22,INK,True).pack(fill='x')
        label(p,'点「录入」后按下组合键，或用下拉框选择。选「关闭」可停用该快捷键。',14,GRAY).pack(fill='x',pady=(5,14))
        for action,title in sc.TITLES.items():
            row=tk.Frame(p,bg=WHITE)
            row.pack(fill='x',pady=5)
            label(row,title,15,INK,True).pack(side='left')
            record=button(row,'录入',lambda a=action:self.record(a))
            record.pack(side='right',padx=(12,0))
            key=ttk.Combobox(row,state='readonly',width=8,font=(FONT,-15),
                             values=[k for k in sc.KEYS if k!='Enter' or action=='S']+[sc.OFF])
            key.pack(side='right')
            label(row,'  +  ',15,GRAY).pack(side='right')
            mod=ttk.Combobox(row,state='readonly',width=15,font=(FONT,-15),values=list(sc.MODS))
            mod.pack(side='right')
            self.rows[action]=(mod,key,record)
            for choice in [key,mod]:
                choice.bind('<<ComboboxSelected>>',lambda e:self.cancel_record())
                choice.bind('<ButtonPress-1>',lambda e:self.cancel_record(),add='+')
        self.repeat=tk.BooleanVar(p,value=app.st.data.get('repeat_write',True))
        tk.Checkbutton(p,text='再次按写信快捷键也能加密',variable=self.repeat,activebackground=WHITE,
                       bg=WHITE,fg=INK,font=(FONT,-14)).pack(anchor='w',pady=(10,4))
        label(p,'前四项在全系统生效。加密键仅在密笺输入栏生效。',13,GRAY).pack(fill='x')
        self.msg=label(p,'',13,'#AD333B')
        self.msg.pack(fill='x',pady=5)
        row=tk.Frame(p,bg=WHITE)
        row.pack(side='bottom',fill='x')
        button(row,'恢复默认',self.reset).pack(side='left')
        button(row,'保存',self.save,True).pack(side='right')
        button(row,'取消',self.close).pack(side='right',padx=10)
        for action,value in app.shortcuts.items():self.set_key(action,value)
        missing=app.bindings.missing() if app.bindings else []
        if missing:self.msg.config(text='当前不可用    '+'、'.join(sc.display(app.shortcuts[a]) for a in missing))

    def set_key(self,action,value):
        mod,key,_=self.rows[action]
        prefix,base=sc.split(value)
        mod.set(prefix)
        key.set(base)

    def cancel_record(self):
        if self.recording:
            self.rows[self.recording][2].config(text='录入',bg=LIGHT,fg=BLUE)
            self.recording=None
        self.msg.config(text='')

    def record(self,action):
        if self.recording==action:return self.cancel_record()
        self.cancel_record()
        self.recording=action
        btn=self.rows[action][2]
        btn.config(text='等待',bg=BLUE,fg=WHITE)
        btn.focus_set()
        self.msg.config(text='请按下组合键。Esc 取消录入。其他软件已占用的组合可用下拉框选择。',fg=BLUE)

    def accept(self,value):
        if self.recording:
            self.set_key(self.recording,value)
            self.cancel_record()

    def capture(self,event):
        if not self.recording:return
        if event.keycode in (16,17,18,160,161,162,163,164,165):return 'break'
        value=sc.event_value(event)
        if value:self.accept(value)
        else:self.msg.config(text='请选择字母、数字、F1 至 F11 或输入栏专用的 Enter。',fg='#AD333B')
        return 'break'

    def escape(self,event=None):
        if self.recording:self.cancel_record()
        else:self.close()
        return 'break'

    def reset(self):
        self.cancel_record()
        for action,value in sc.DEFAULTS.items():self.set_key(action,value)
        self.repeat.set(True)
        self.msg.config(text='已填入默认按键，点「保存」后生效。',fg=BLUE)

    def save(self):
        self.cancel_record()
        values={a:sc.combine(m.get(),k.get()) for a,(m,k,_) in self.rows.items()}
        try:self.app.configure_keys(values,self.repeat.get())
        except ValueError as err:
            self.msg.config(text=str(err),fg='#AD333B')
            return
        except Exception:
            self.msg.config(text='保存失败，请检查账户权限。原快捷键未更改。',fg='#AD333B')
            return
        self.close()

    def close(self):
        self.app.editor=None
        self.win.destroy()
