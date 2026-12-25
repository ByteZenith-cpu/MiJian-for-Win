"""Show a selectable copy of each sealed message, even when clipboard access fails."""
import tkinter as tk
import desktop as d

BLUE='#272CC4'
FONT='Microsoft YaHei UI'

class CipherBox(tk.Frame):
    def __init__(self,parent,app,token):
        super().__init__(parent,bg='white')
        self.app=app
        self.token=token
        self.pack(fill='x',padx=8,pady=(0,8))
        area=tk.Frame(self,bg='#F1F4FC')
        area.pack(fill='both',expand=True)
        self.text=t=tk.Text(area,width=50,height=min(6,max(3,len(token)//55+1)),wrap='char',
                            font=('Consolas',-14),fg='#16205B',bg='#F1F4FC',bd=0,relief='flat',
                            padx=9,pady=8,exportselection=False,cursor='xterm')
        if len(token)>275:
            scroll=tk.Scrollbar(area,command=t.yview)
            scroll.pack(side='right',fill='y')
            t.configure(yscrollcommand=scroll.set)
        t.insert('1.0',token)
        t.configure(state='disabled')
        t.pack(fill='both',expand=True)
        t.bind('<Control-a>',self.select_all)
        row=tk.Frame(self,bg='white')
        row.pack(fill='x',pady=(6,0))
        for title,fn,primary in [('再次复制',self.copy,True),('全选',self.select_all,False)]:
            tk.Button(row,text=title,command=fn,bg=BLUE if primary else '#E9ECFF',
                      fg='white' if primary else BLUE,cursor='hand2',font=(FONT,-13,'bold'),
                      padx=11,pady=3,bd=0,relief='flat').pack(side='right',padx=(6,0))
        self.status=tk.Label(row,text='正在复制…',font=(FONT,-13),fg=BLUE,bg='white',
                             justify='left',wraplength=275,anchor='w')
        self.status.pack(side='left')

    def select_all(self,event=None):
        self.text.focus_force()
        self.text.tag_add('sel','1.0','end-1c')
        self.status.config(text='已全选，按 Ctrl + C 复制',fg=BLUE)
        return 'break'

    def copy(self):
        try:
            self.app.copy(self.token)
            copied=self.app.clipboard_matches(self.token)
        except Exception:
            copied=False
        self.status.config(text='已复制密文' if copied else '未确认复制成功，请重试或全选复制',
                           fg=BLUE if copied else '#AC3446')
        return copied
