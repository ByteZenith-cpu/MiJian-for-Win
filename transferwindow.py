"""Explicit export and preview-before-import UI for a portable identity."""
import tkinter as tk
from tkinter import filedialog,messagebox as mb
from datetime import datetime
from pathlib import Path
from inputbar import label,INK,GRAY,WHITE,BLUE,FONT,RED
from core import card,code
from migration import ImportPlan,read_file,export_file

def button(parent,title,fn,primary=False):
    return tk.Button(parent,text=title,command=fn,relief='flat',bd=0,padx=14,pady=8,
                     font=(FONT,-14,'bold'),cursor='hand2',activebackground='#DDE3FF',
                     bg=BLUE if primary else '#EBEEFF',fg=WHITE if primary else BLUE)

class Transfer:
    def __init__(self,app):
        self.app=app
        self.win,self.panel=app.dialog('密钥迁移',564,392)
        self.win.grab_set()
        self.home()

    def heading(self,title):
        for child in self.panel.winfo_children():child.destroy()
        label(self.panel,title,21,INK,True).pack(fill='x',pady=(0,9))

    def info(self,message,color=GRAY):
        label(self.panel,message,14,color,wraplength=510,justify='left').pack(fill='x',pady=(3,9))

    def home(self):
        self.heading('换电脑，继续用原来的名片')
        self.info('旧电脑导出加密文件，另记一串迁移码。在新电脑导入后，好友仍可使用原来的公钥。旧电脑会保留原密钥。')
        self.info('本机安全码    '+code(card(self.app.st.me)),INK)
        self.contacts=tk.BooleanVar(self.win,True)
        tk.Checkbutton(self.panel,text='导出时一并携带通讯录（含邮箱）',variable=self.contacts,
                       bg=WHITE,fg=INK,activebackground=WHITE,font=(FONT,-14,'bold')).pack(anchor='w')
        self.info('文件含当前和已保留的旧私钥。拿到文件和迁移码的人可以冒用你的身份。请分开保管，只在可信电脑上操作。',RED)
        row=tk.Frame(self.panel,bg=WHITE)
        row.pack(side='bottom',fill='x')
        button(row,'旧电脑 · 导出',self.export,True).pack(side='left')
        button(row,'新电脑 · 导入',self.choose).pack(side='left',padx=8)
        button(row,'关闭',self.win.destroy).pack(side='right')

    def export(self):
        name='MiJian-'+datetime.now().strftime('%Y%m%d-%H%M%S')+'.mjb'
        path=filedialog.asksaveasfilename(parent=self.win,title='保存加密迁移文件',initialfile=name,
             defaultextension='.mjb',filetypes=[('密笺迁移文件','*.mjb')])
        if not path:return
        try:value=export_file(self.app.st,path,self.contacts.get())
        except FileExistsError:
            return mb.showerror('未导出','请使用新文件名，已有文件不会被覆盖。',parent=self.win)
        except Exception:
            return mb.showerror('未导出','请检查磁盘权限，选择新的 .mjb 文件名。',parent=self.win)
        self.show_code(value,Path(path).name)

    def show_code(self,value,name):
        self.heading('已导出，请单独记下迁移码')
        self.info('迁移文件    '+name[:55])
        self.info('迁移码只在此处显示，5 分钟后关闭。请抄下或存入可信密码管理器。',INK)
        field=tk.Entry(self.panel,font=('Consolas',-19,'bold'),relief='flat',justify='center',
                       fg=BLUE,readonlybackground='#EFF2FF',exportselection=False)
        field.insert(0,value)
        field.configure(state='readonly')
        field.pack(fill='x',ipady=10,pady=5)
        self.info('别把迁移码和文件放在一起。每次导出都会生成新的迁移码。若丢失，请用原电脑重新导出。',RED)
        self.info('在新电脑打开「我的名片 → 密钥迁移 → 新电脑 · 导入」。')
        button(self.panel,'我已记下，关闭',self.win.destroy,True).pack(side='bottom',anchor='e')
        self.win.after(300000,self.win.destroy)

    def choose(self):
        path=filedialog.askopenfilename(parent=self.win,title='打开密笺迁移文件',
                                        filetypes=[('密笺迁移文件','*.mjb')])
        if not path:return
        try:blob=read_file(path)
        except OSError:
            return mb.showerror('无法打开','请检查文件路径和读取权限。',parent=self.win)
        self.import_form(blob,Path(path).name)

    def import_form(self,blob,name):
        self.heading('导入前先核对身份')
        self.info('已选择    '+name[:55])
        self.info('输入旧电脑显示的迁移码。验证后先显示安全码，确认前不会修改本机密钥。')
        self.entry=tk.Entry(self.panel,show='●',font=(FONT,-16),bg='#EFF2FF',
                            exportselection=False,relief='flat')
        self.entry.pack(fill='x',ipady=8,pady=7)
        self.entry.focus_force()
        self.info('请只导入自己的迁移文件。迁移码和备忘录口令用途不同。',RED)
        self.message=label(self.panel,'',13,RED,wraplength=505)
        self.message.pack(fill='x')
        row=tk.Frame(self.panel,bg=WHITE)
        row.pack(side='bottom',fill='x')
        button(row,'返回',self.home).pack(side='left')
        button(row,'核对安全码',lambda:self.preview(blob),True).pack(side='right')
        self.entry.bind('<Return>',lambda e:self.preview(blob))
        self.win.after(300000,self.win.destroy)

    def preview(self,blob):
        try:plan=ImportPlan(self.app.st,blob,self.entry.get())
        except ValueError as err:
            self.message.config(text=str(err))
            return
        except Exception:
            self.message.config(text='无法读取此迁移文件。当前账户未更改。')
            return
        self.entry.delete(0,'end')
        detail=('请与旧电脑「我的名片」上的安全码逐组核对。\n\n将使用的安全码\n'+plan.fingerprint+
                '\n\n当前安全码\n'+code(card(self.app.st.me))+
                '\n\n本机原有密钥会保留。合并后有 '+str(len(plan.previous))+' 把历史密钥，仅用于解密。'+
                '\n新增 '+str(plan.added)+' 位待核对联系人，跳过 '+str(plan.skipped)+' 项重复或冲突。'+
                '\n\n安全码与旧电脑一致，确认导入？')
        if not mb.askyesno('确认密钥迁移',detail,default='no',parent=self.win):return
        try:plan.commit(self.app.st)
        except Exception:
            self.message.config(text='无法保存，请检查磁盘及权限。当前身份未更改。')
            return
        self.win.destroy()
        self.app.clear_result()
        self.app.mycard()
        mb.showinfo('迁移完成','请试读旧消息，重新核对新导入的联系人。旧电脑和备份仍有解密能力，请妥善保管。',parent=self.app.r)
