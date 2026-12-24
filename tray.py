"""Windows notification area icon. One hidden window on the hotkey thread."""
import ctypes as c
from ctypes import wintypes as w
class IconData(c.Structure):
    _fields_=[('cbSize',w.DWORD),('hWnd',w.HWND),('uID',w.UINT),('uFlags',w.UINT),
              ('uCallbackMessage',w.UINT),('hIcon',w.HICON),('szTip',w.WCHAR*128),
              ('dwState',w.DWORD),('dwStateMask',w.DWORD),('szInfo',w.WCHAR*256),
              ('uTimeout',w.UINT),('szInfoTitle',w.WCHAR*64),('dwInfoFlags',w.DWORD),
              ('guidItem',c.c_byte*16),('balloon',w.HICON)]
u=c.windll.user32
notify=c.windll.shell32.Shell_NotifyIconW
u.CreateWindowExW.restype=w.HWND
u.LoadImageW.restype=w.HICON
u.SetWindowLongPtrW.restype=c.c_void_p
u.CallWindowProcW.restype=c.c_ssize_t
u.CallWindowProcW.argtypes=[c.c_void_p,w.HWND,w.UINT,w.WPARAM,w.LPARAM]
class Tray:
    visible=False
    def __init__(self,events,icon):
        self.events=events;self.icon=icon
    def init(self):
        self.data=IconData()
        self.data.cbSize=c.sizeof(IconData)
        hwnd=u.CreateWindowExW(0,'STATIC','MiJianTray',0,0,0,0,0,None,None,None,None)
        if not hwnd:return
        self.data.hWnd=hwnd
        self.data.hIcon=u.LoadImageW(None,str(self.icon),1,32,32,0x10)
        if not self.data.hIcon:return
        self.data.uID=1;self.data.uFlags=7;self.data.uCallbackMessage=0x8002
        self.data.szTip='密笺 for Win · 单击打开'
        self.restart=u.RegisterWindowMessageW('TaskbarCreated')
        callback=c.WINFUNCTYPE(c.c_ssize_t,w.HWND,w.UINT,w.WPARAM,w.LPARAM)
        self.proc=callback(self.handler)
        self.old=u.SetWindowLongPtrW(w.HWND(hwnd),-4,self.proc)
        if self.old:self.visible=bool(notify(0,c.byref(self.data)))
    def handler(self,hwnd,msg,wp,lp):
        if msg==0x8002 and lp in (0x202,0x205):
            self.events.put(('open',None));return 0
        if msg==self.restart:
            self.visible=bool(notify(0,c.byref(self.data)));return 0
        return u.CallWindowProcW(self.old,hwnd,msg,wp,lp)
    def stop(self):
        if self.visible:notify(2,c.byref(self.data))
        self.visible=False
    def updated(self,version):
        bubble=IconData()
        bubble.cbSize=c.sizeof(bubble)
        bubble.hWnd=self.data.hWnd
        bubble.uID=self.data.uID
        bubble.uFlags=16
        bubble.dwInfoFlags=1
        bubble.szInfoTitle='密笺 '+version+' 可用'
        bubble.szInfo='点托盘图标，在「设置与更新」里安装新版。'
        notify(1,c.byref(bubble))
