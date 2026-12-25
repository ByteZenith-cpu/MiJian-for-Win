"""The only network client is an interruptible update process."""
import multiprocessing as mp
import threading
from pathlib import PureWindowsPath
import ctypes

OFFLINE='已禁止联网'
blocked=False

def guard(event,args):
    if not blocked:return
    if event in ('urllib.Request','http.client.connect','socket.getaddrinfo','socket.gethostbyname',
                 'socket.gethostbyaddr','socket.getnameinfo','socket.sendto','socket.sendmsg'):
        raise PermissionError(OFFLINE)
    if event=='socket.connect':
        address=args[1]
        # Windows asyncio uses a loopback socket pair for local OCR callbacks.
        if not isinstance(address,tuple) or address[0] not in ('127.0.0.1','::1'):
            raise PermissionError(OFFLINE)

def local_path(path):
    if not blocked:return
    target=PureWindowsPath(path)
    if (not target.is_absolute() or len(target.drive)!=2 or
        ctypes.windll.kernel32.GetDriveTypeW(target.anchor) not in (2,3,6)):
        raise PermissionError('禁止联网时请选择本地磁盘或 U 盘')

def worker(pipe,base):
    import upgrade
    try:
        item=upgrade.check(base)
        if item is None:pipe.send_bytes(b'current')
        else:
            pipe.send_bytes(b'update')
            for data in item[1:]:pipe.send_bytes(data)
    except Exception as err:
        reason=str(err) if isinstance(err,ValueError) else '连接失败，请稍后重试'
        try:pipe.send_bytes(b'error:'+reason.encode('utf8')[:1024])
        except OSError:pass
    finally:pipe.close()

def receive(pipe):
    import upgrade
    status=pipe.recv_bytes(2048)
    if status==b'current':return '已是最新版本  '+upgrade.VERSION,None
    if status.startswith(b'error:'):return status[6:].decode('utf8',errors='replace'),None
    if status!=b'update':raise ValueError('无效的更新响应')
    m,s,p=(pipe.recv_bytes(n) for n in (8192,256,104857600))
    data=upgrade.verify(m,s,p)
    if upgrade.version(data['version'])<=upgrade.version(upgrade.VERSION):
        raise ValueError('版本错误')
    return '新版 '+data['version']+'  ·  '+data['notes'],(data,m,s,p)

class UpdateTask:
    def __init__(self,events):
        self.events=events
        self.process=None
        self.generation=0

    def start(self,base):
        if blocked:raise PermissionError(OFFLINE)
        self.stop()
        generation=self.generation
        context=mp.get_context('spawn')
        rx,tx=context.Pipe(duplex=False)
        job=context.Process(target=worker,args=(tx,base),daemon=True)
        try:job.start()
        except Exception:
            rx.close()
            raise
        finally:tx.close()
        self.process=job
        def listen():
            try:result=receive(rx)
            except Exception:result=('更新检查已中断，请稍后重试',None)
            finally:rx.close()
            if generation==self.generation:self.events.put(('checked',(generation,result)))
        threading.Thread(target=listen,daemon=True).start()

    def stop(self):
        self.generation+=1
        job=self.process
        if job is not None:
            if job.is_alive():job.terminate()
            job.join()
            job.close()
            self.process=None
