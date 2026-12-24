import ctypes as c, ctypes.wintypes as w, asyncio, os
from pathlib import Path
from PIL import ImageGrab,Image,ImageOps
from core import need, norm
u,k=c.windll.user32,c.windll.kernel32
u.GetForegroundWindow.restype=w.HWND
u.GetAncestor.restype=w.HWND
u.WindowFromPoint.restype=w.HWND
k.OpenProcess.restype=w.HANDLE
u.GetClipboardData.restype=w.HANDLE
k.GlobalLock.restype=c.c_void_p
k.GlobalSize.restype=c.c_size_t
u.MonitorFromPoint.restype=w.HANDLE

class GuiInfo(c.Structure):
    _fields_=[('size',w.DWORD),('flags',w.DWORD)]+[
        (name,w.HWND) for name in ('active','focus','capture','menu','move','caret')
    ]+[('rect',w.RECT)]

class MonitorInfo(c.Structure):
    _fields_=[('size',w.DWORD),('monitor',w.RECT),('work',w.RECT),('flags',w.DWORD)]

def input_anchor(h=None):
    """Use a visible system caret in this chat or its lower client area."""
    point=w.POINT()
    u.GetCursorPos(c.byref(point))
    if h:
        x,y,width,height,dpi=frame(h)
        point=w.POINT(x+int(width*.60)-225,y+height-round(68*dpi/96))
        info=GuiInfo()
        info.size=c.sizeof(info)
        if (u.GetGUIThreadInfo(u.GetWindowThreadProcessId(w.HWND(h),None),c.byref(info))
            and info.caret and u.GetAncestor(info.caret,2)==h):
            caret=w.POINT(info.rect.left,info.rect.top)
            if (u.ClientToScreen(info.caret,c.byref(caret)) and x<=caret.x<x+width
                and y+height//2<=caret.y<y+height):
                point=caret
    monitor=MonitorInfo()
    monitor.size=c.sizeof(monitor)
    handle=u.MonitorFromPoint(point,2)
    if not u.GetMonitorInfoW(w.HANDLE(handle),c.byref(monitor)):
        return (point.x,point.y),(0,0,u.GetSystemMetrics(0),u.GetSystemMetrics(1))
    a=monitor.work
    return (point.x,point.y),(a.left,a.top,a.right,a.bottom)

def bar_position(anchor,width,height):
    (x,y),(l,t,r,b)=anchor
    top=y-height-10
    if top<t+6:top=y+28
    return max(l+6,min(x,r-width-6)),max(t+6,min(top,b-height-6))

def position_bar(win,anchor):
    win.update_idletasks()
    width,height=win.winfo_reqwidth(),win.winfo_reqheight()
    x,y=bar_position(anchor,width,height)
    win.geometry(f'{width}x{height}+{x}+{y}')
    win.update_idletasks()
    u.SetWindowPos(w.HWND(u.GetAncestor(win.winfo_id(),2)),-1,x,y,width,height,0x10)

def foreground():
    h=u.GetForegroundWindow()
    pid=w.DWORD()
    u.GetWindowThreadProcessId(w.HWND(h),c.byref(pid))
    p=k.OpenProcess(0x1000,False,pid)
    if not p:return None
    try:
        sz=w.DWORD(2048);path=c.create_unicode_buffer(sz.value)
        if not k.QueryFullProcessImageNameW(w.HANDLE(p),0,path,c.byref(sz)):return None
        if Path(path.value).name.lower() not in ('weixin.exe','wechat.exe'):return None
        return h
    finally:k.CloseHandle(w.HANDLE(p))
def frame(h):
    r=w.RECT();pt=w.POINT()
    need(u.GetClientRect(w.HWND(h),c.byref(r)) and u.ClientToScreen(w.HWND(h),c.byref(pt)),'微信窗口不可用')
    return pt.x,pt.y,r.right,r.bottom,u.GetDpiForWindow(w.HWND(h)) or 96
def capture(h,region):
    need(h and foreground()==h,'请先点击微信的聊天输入框')
    need(region,'首次使用请在微信按 Ctrl + Alt + T，框选聊天标题')
    x,y,width,height,dpi=frame(h)
    left,top,right,bottom,d=region
    need(d==dpi and 0<=left<right<=width and 0<=top<bottom<=min(height,round(165*dpi/96)),'请在当前窗口重新按 Ctrl + Alt + T 框选标题')
    for px in (left+1,(left+right)//2,right-1):
        for py in (top+1,(top+bottom)//2,bottom-1):
            child=u.WindowFromPoint(w.POINT(x+px,y+py))
            need(u.GetAncestor(w.HWND(child),2)==h,'微信标题被其他窗口遮挡')
    im=ImageGrab.grab((x+left,y+top,x+right,y+bottom),all_screens=True)
    need(foreground()==h and frame(h)==(x,y,width,height,dpi),'窗口已变化，请重新识别')
    return im
async def recognize(image):
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.graphics.imaging import SoftwareBitmap,BitmapPixelFormat,BitmapAlphaMode
    from winrt.windows.storage.streams import DataWriter
    langs=list(OcrEngine.available_recognizer_languages)
    lang=next((v for v in langs if v.language_tag.startswith('zh-Hans')),None)
    engine=OcrEngine.try_create_from_language(lang) if lang else OcrEngine.try_create_from_user_profile_languages()
    need(engine,'请在 Windows 语言选项安装中文 OCR')
    g=ImageOps.grayscale(image)
    if g.getpixel((0,0))<100:g=ImageOps.invert(g)
    scale=min(4,3200//g.width)
    img=ImageOps.expand(g.resize((g.width*scale,g.height*scale),Image.Resampling.LANCZOS),20,255).convert('RGBA')
    writer=DataWriter();writer.write_bytes(img.tobytes('raw','BGRA'))
    bmp=SoftwareBitmap.create_copy_from_buffer(writer.detach_buffer(),BitmapPixelFormat.BGRA8,img.width,img.height,BitmapAlphaMode.IGNORE)
    result=await engine.recognize_async(bmp)
    lines=[norm(line.text) for line in result.lines if line.text.strip()]
    need(len(lines)==1,'没有读到唯一的姓名，请重新框选标题')
    return lines[0]
def title(h,region):
    return asyncio.run(recognize(capture(h,region)))
def clipboard():
    if not u.OpenClipboard(None):return ''
    try:
        handle=w.HANDLE(u.GetClipboardData(13))
        if not handle.value:return ''
        n=k.GlobalSize(handle)
        if n<4 or n>8192:return ''
        addr=k.GlobalLock(handle)
        if not addr:return ''
        try:return c.wstring_at(addr,n//2).partition('\0')[0].strip()
        finally:k.GlobalUnlock(handle)
    finally:u.CloseClipboard()
def paste(h):
    need(foreground()==h,'微信已切换，密文已复制')
    need(not any(u.GetAsyncKeyState(x)&0x8000 for x in (16,17,18,91,92)),'快捷键还未松开，请手动粘贴密文')
    for key,flags in [(17,0),(86,0),(86,2),(17,2)]:
        u.keybd_event(key,0,flags,0)
def hotkeys():
    return {ch:bool(u.RegisterHotKey(None,200+i,0x4003,ord(ch))) for i,ch in enumerate('BCT')}
def poll():
    msg=w.MSG()
    while u.PeekMessageW(c.byref(msg),None,0x312,0x312,1):
        if 200<=msg.wParam<=202:yield 'BCT'[msg.wParam-200]
