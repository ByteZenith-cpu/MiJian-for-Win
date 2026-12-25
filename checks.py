"""Integration smoke test with temporary identities. Does not read WeChat or the clipboard."""
import asyncio,sys,tempfile,re,traceback
from pathlib import Path
import tkinter as tk
from PIL import Image,ImageDraw,ImageFont
import desktop,core,upgrade
def rotation_tests(a,b,m,ok):
    def rejects(fn):
        try:fn()
        except (ValueError,OSError):return
        raise AssertionError('unexpected success')
    a.book['张小明']['verified']=True
    a.save()
    before=b.path.read_bytes()
    old=core.card(b.me)
    write=b._write
    def fail(_):raise OSError('simulated write failure')
    b._write=fail
    rejects(lambda:b.rotate(keep_old=False))
    assert core.card(b.me)==old and b.path.read_bytes()==before
    b._write=write
    new=b.rotate(keep_old=True)
    b=core.State(b.path.parent)
    assert core.card(b.me)==new!=old
    assert b.decrypt(m)[0].startswith('旧密钥')
    assert b.decrypt(m)[1]=='测试☕️'
    rejects(lambda:a.replace_card('张小明',old))
    rejects(lambda:a.replace_card('张小明',core.card(a.me)))
    assert a.book['张小明']['verified']
    a.replace_card('张小明',new)
    a=core.State(a.path.parent)
    assert a.book['张小明']==dict(card=new,verified=False,email='test@example.com')
    fresh=core.seal('新的名片',new,a.me)
    assert b.decrypt(fresh)[1]=='新的名片'
    assert a.decrypt(core.seal('回复',core.card(a.me),b.me))[0]=='张小明 · 安全码未核对'
    b.forget_previous()
    b=core.State(b.path.parent)
    rejects(lambda:b.decrypt(m))
    assert b.decrypt(fresh)[1]=='新的名片'
    b.rotate(keep_old=True)
    b.rotate(keep_old=False)
    b=core.State(b.path.parent)
    rejects(lambda:b.decrypt(fresh))
    assert not b.data['previous']
    ok('rotation, failure rollback, history opt-in/purge, replace and reverify')

def bar_tests(app,peer,ok):
    import inputbar,toolbar
    assert desktop.bar_position(((-10,30),(-1920,0,0,1080)),500,90)==(-506,58)
    assert toolbar.toolbar_position((100,20,900,700,96),[20,82])==(778,596)
    test_menu=toolbar.Toolbar(app)
    assert not test_menu.target
    from unittest.mock import patch
    from types import SimpleNamespace
    click=SimpleNamespace(x=68,y=20)
    with patch.object(desktop,'foreground',return_value=None) as current, \
         patch.object(desktop,'active_work_area',return_value=(-1920,0,0,1040)), \
         patch.object(desktop,'frame',return_value=(100,20,900,700,96)) as frame, \
         patch.object(app,'write_to') as write:
        test_menu.refresh()
        assert test_menu.point is None
        app.toggle_global_bar()
        test_menu.refresh()
        assert test_menu.point==(-234,910) and core.State(app.st.path.parent).data['global_bar']
        frame.assert_not_called()
        current.return_value=123
        test_menu.press(click)
        write.assert_not_called()
        test_menu.refresh()
        assert test_menu.target==123 and test_menu.point==(778,596)
        current.return_value=None
        test_menu.press(click)
        write.assert_not_called()
        test_menu.refresh()
        test_menu.press(click)
        write.assert_called_once_with(None)
        app.toggle_global_bar()
        test_menu.refresh()
        assert test_menu.point is None and not core.State(app.st.path.parent).data['global_bar']
        current.return_value=123
        test_menu.refresh()
        assert test_menu.target==123
        test_menu.hide()
    ok('global bar, independent WeChat mode, monitor bounds, stale window, persistence')
    sent=[]
    app.copy=sent.append
    app.clipboard_matches=lambda token:bool(sent and sent[-1]==token)
    before=inputbar.notice
    inputbar.notice=lambda *a:None
    try:
        bar=inputbar.InputBar(app)
        bar.reading=True
        bar.draft.insert('1.0','测试中文输入')
        bar.send()
        assert not sent
        bar.select('张小明',False)
        bar.identified('其他人')
        assert not bar.automatic and bar.name=='张小明'
        bar.draft.insert('end','字'*400)
        bar.send()
        assert not sent and bar.counter['fg']==inputbar.RED
        bar.draft.delete('1.0','end')
        bar.draft.insert('1.0','密笺输入栏')
        bar.send()
        assert len(sent)==1 and sent[0].startswith('MJA1.')
        assert peer.decrypt(sent[0])[1]=='密笺输入栏' and not app.writer
        bar=inputbar.InputBar(app,name='张小明')
        bar.draft.insert('1.0','不应发送')
        bar.cancel()
        bar.send()
        assert not app.writer and len(sent)==1
        bar=inputbar.InputBar(app,name='张小明')
        bar.draft.insert('1.0','旧名片禁止提交')
        app.st.replace_card('张小明',core.card(core.State(peer.path.parent/'test').me))
        bar.send()
        assert len(sent)==1
        bar.cancel()
    finally:inputbar.notice=before
    ok('toolbar, IME bar, Chinese, guarded send, length, cancel, stale recipient')

def chat_tests(app,peer,ok):
    import inputbar
    original=desktop.title,desktop.clipboard,desktop.paste,inputbar.notice
    seen=[]
    try:
        desktop.title=lambda *args:'张小明'
        desktop.clipboard=lambda:'only ciphertext'
        desktop.paste=lambda handle:seen.append(handle)
        inputbar.notice=lambda *args:None
        app.st.book['张小明']['verified']=True
        bar=inputbar.InputBar(app,name='张小明')
        bar.h=123
        bar.select('张小明',True)
        assert bar.automatic
        bar.close()
        bar.insert('only ciphertext')
        bar.insert('clipboard changed')
        desktop.title=lambda *args:'小张'
        bar.insert('only ciphertext')
        desktop.title=lambda *args:'张小明'
        app.st.book['张小明']['verified']=False
        bar.insert('only ciphertext')
        assert seen==[123]
    finally:desktop.title,desktop.clipboard,desktop.paste,inputbar.notice=original
    sample=core.State(peer.path.parent/'manual')
    pub=core.raw(sample.me)
    app.st.add('好友 A',core.encode(pub))
    assert not app.st.book['好友 A']['verified']
    for label,token in [('好友 B',pub.hex()),('好友 A',core.card(peer.me)),('损坏','abc'),('自己',core.card(app.st.me))]:
        try:app.st.add(label,token)
        except ValueError:continue
        raise AssertionError('invalid or duplicate entry')
    assert core.State(app.st.path.parent).book['好友 A']['card']==core.card(sample.me)
    ok('automatic fill only in verified unchanged chat, raw public keys, duplicates')
def note_tests(app,ok):
    import notes
    phrase='个人备忘录互操作测试 · 2026 口令'
    text='中文备忘录\n明天下午三点 ☕️\n'+'字'*1800
    original=app.st.path.read_bytes()
    t=notes.lock(text,phrase,phrase)
    assert t.startswith('MJN1.') and t!=notes.lock(text,phrase,phrase)
    assert notes.unlock(t[:100]+'\r\n'+t[100:],phrase)==text
    for op in [lambda:notes.lock(text,'123','123'),
               lambda:notes.lock(text,phrase,phrase+'!'),
               lambda:notes.lock('a'*(notes.LIMIT+1),phrase,phrase),
               lambda:notes.unlock(t,phrase+'!'),
               lambda:notes.unlock(t[:-4],phrase),
               lambda:notes.unlock(t[:65]+('B' if t[65]=='A' else 'A')+t[66:],phrase),
               lambda:notes.unlock('MJA1.'+t[5:],phrase)]:
        try:op()
        except ValueError:continue
        raise AssertionError('invalid personal note accepted')
    assert app.st.path.read_bytes()==original
    ok('MJN1 long Unicode round-trip, randomized encryption, wrong password and corruption')

def result_tests(app,ok):
    import inputbar
    target=app.st.last_recipient()
    assert target is None  # prior contact replaced
    saved=app.copy,app.clipboard_matches
    clipboard=[]
    def locked(token):raise tk.TclError('simulated clipboard lock')
    app.copy=locked
    try:
        bar=inputbar.InputBar(app,name='好友 A')
        bar.draft.insert('1.0','剪贴板失败后再复制')
        bar.send()
        box=bar.output
        assert box.text.get('1.0','end-1c')==box.token and '未确认' in box.status['text']
        app.copy=clipboard.append
        app.clipboard_matches=lambda token:False
        assert not box.copy()
        app.clipboard_matches=lambda token:clipboard[-1]==token
        assert box.copy() and clipboard==[box.token,box.token]
        assert core.State(app.st.path.parent).last_recipient()=='好友 A'
        bar=inputbar.InputBar(app)
        assert bar.name=='好友 A' and not bar.automatic and '上次' in bar.hint['text']
        bar.cancel()
        old=app.st.data['box']
        app.st.data['box']=None
        bar=inputbar.InputBar(app)
        bar.h=1
        bar.name=bar.token=None
        bar.reading=True
        bar.identified('其他未保存的姓名')
        assert bar.name is None and not bar.automatic
        bar.reading=True
        bar.identified('张小明')
        assert bar.name=='张小明'
        bar.close()
        app.st.data['box']=old
    finally:app.copy,app.clipboard_matches=saved
    ok('clipboard lock, mismatch, retry same ciphertext, previous contact and title precedence')

def shortcut_tests(app,ok):
    import shortcuts as sc
    class Backend:
        def __init__(self):self.slots={}
        def register(self,slot,value):
            if value=='Alt+F8' or value in self.slots.values():return False
            self.slots[slot]=value
            return True
        def release(self,slot):del self.slots[slot]
        def close(self):assert not self.slots
    backend=Backend()
    assert app.shortcuts==sc.DEFAULTS
    app.bindings=sc.Bindings(backend,app.shortcuts)
    original=backend.slots.copy()
    old=app.st.path.read_bytes()
    for invalid in [dict(B='Ctrl+Alt+C'),dict(B='X'),dict(B='Ctrl+V'),
                    dict(B='Ctrl+Shift+K',T='Alt+F8'),dict(S='Alt+F8')]:
        try:app.configure_keys(dict(sc.DEFAULTS,**invalid),False)
        except ValueError:pass
        else:raise AssertionError('invalid or unavailable shortcut accepted')
        assert backend.slots==original and old==app.st.path.read_bytes()
    def fail():raise OSError('disk failure')
    try:app.bindings.apply(dict(sc.DEFAULTS,C='Ctrl+Shift+H'),fail)
    except OSError:pass
    else:raise AssertionError('save failure not reported')
    assert backend.slots==original and app.shortcuts==sc.DEFAULTS
    legacy=dict(B='Ctrl+Alt+C',C='Ctrl+Alt+B',T=sc.OFF,S='Shift+Enter')
    assert sc.load(dict(shortcuts=legacy))==dict(legacy,M=sc.DEFAULTS['M'])
    legacy['T']='Ctrl+Alt+J'
    assert sc.load(dict(shortcuts=legacy))==dict(legacy,M=sc.OFF)
    swapped=dict(legacy,T=sc.OFF,M=sc.OFF)
    app.configure_keys(swapped,False)
    assert app.bindings.action(app.bindings.live['Ctrl+Alt+B'])=='C'
    assert set(backend.slots.values())=={swapped['B'],swapped['C']}
    stored=core.State(app.st.path.parent)
    assert sc.load(stored.data)==swapped and not stored.data['repeat_write']
    assert stored.book==app.st.book and core.card(stored.me)==core.card(app.st.me)
    app.edit_shortcuts()
    app.editor.reset()
    app.editor.save()
    assert app.shortcuts==sc.DEFAULTS and app.st.data['repeat_write']
    app.bindings.close()
    ok('custom shortcuts, swap, disable, collision, save failure rollback, reload and reset')

def migration_tests(root,ok):
    import migration
    source=core.State(root/'old')
    dest=core.State(root/'new')
    peer=core.State(root/'correspondent')
    prior=core.seal('旧电脑历史消息',core.card(source.me),peer.me)
    source.rotate(keep_old=True)
    source.add('联系人',core.card(peer.me),'mail@example.com')
    source.book['联系人']['verified']=True
    source.save()
    sent=core.seal('发给原名片',core.card(source.me),peer.me)
    local=core.seal('新电脑原有的消息',core.card(dest.me),peer.me)
    dest.data['offline']=True
    dest.save()
    path=root/'test.mjb'
    secret=migration.export_file(source,path,True)
    blob=migration.read_file(path)
    assert source.data['key'].encode() not in blob and secret.encode() not in blob
    assert '联系人'.encode() not in blob
    before=dest.path.read_bytes()
    for packet,key in [(blob,'F'*32),(blob[:-1],secret),(blob[:-1]+bytes([blob[-1]^1]),secret)]:
        try:migration.ImportPlan(dest,packet,key)
        except ValueError:continue
        raise AssertionError('invalid migration accepted')
    plan=migration.ImportPlan(dest,blob,secret.replace('-',' ').lower())
    assert plan.fingerprint==core.code(core.card(source.me))
    assert dest.path.read_bytes()==before
    write=dest._write
    def fail(account):raise OSError('simulated failure')
    dest._write=fail
    try:plan.commit(dest)
    except OSError:pass
    else:raise AssertionError('failure not reported')
    assert dest.path.read_bytes()==before and dest.decrypt(local)[1]=='新电脑原有的消息'
    dest._write=write
    plan.commit(dest)
    dest=core.State(root/'new')
    assert core.card(source.me)==core.card(dest.me)
    assert dest.data['offline'] and not dest.book['联系人']['verified']
    assert dest.book['联系人']['email']=='mail@example.com'
    assert dest.decrypt(prior)[1]=='旧电脑历史消息'
    assert dest.decrypt(sent)[1]=='发给原名片'
    assert dest.decrypt(local)[1]=='新电脑原有的消息'
    assert migration.ImportPlan(dest,blob,secret).skipped==1
    backup,key=migration.pack(source,False)
    assert not migration.unpack(backup,key)['contacts'] and 'emails' not in migration.unpack(backup,key)
    ok('encrypted migration, tamper, preview, rollback, old and local keys, no contact overwrite')

def idle_worker(pipe,base):
    import time
    time.sleep(30)

def current_worker(pipe,base):
    pipe.send_bytes(b'current')
    pipe.close()

def startup_tests(ok):
    import startup
    class MemoryRegistry:
        HKEY_CURRENT_USER,REG_SZ,KEY_QUERY_VALUE,KEY_SET_VALUE=1,2,3,4
        data={}
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def OpenKey(self,root,key,reserved,access):
            assert root==self.HKEY_CURRENT_USER and key==startup.RUN
            return self
        CreateKeyEx=OpenKey
        def QueryValueEx(self,handle,name):
            if name not in self.data:raise FileNotFoundError()
            return self.data[name],self.REG_SZ
        def SetValueEx(self,handle,name,reserved,kind,value):self.data[name]=value
        def DeleteValue(self,handle,name):del self.data[name]
    real=startup.winreg,startup.sys
    startup.winreg=MemoryRegistry()
    startup.sys=type('Bundled',(),{'frozen':True,'executable':r'C:\Test App\MiJian.exe'})
    try:
        assert not startup.enabled()
        startup.set_enabled(True)
        assert startup.enabled() and startup.command()==r'"C:\Test App\MiJian.exe" --startup'
        startup.set_enabled(False)
        assert not startup.enabled() and not startup.winreg.data
    finally:startup.winreg,startup.sys=real
    ok('sign-in enable and disable with mock registry, quoted path')

def offline_tests(app,ok):
    import network,sys,queue
    original=network.worker
    sys.addaudithook(network.guard)
    events=queue.Queue()
    test=network.UpdateTask(events)
    network.worker=current_worker
    try:
        test.start('1.0.0')
        event,(generation,(status,data))=events.get(timeout=15)
        assert event=='checked' and generation==test.generation and status.startswith('已是最新版本')
    finally:
        test.stop()
        network.worker=original
    network.worker=idle_worker
    try:
        app.item=('test',)
        app.check(True)
        assert app.updater.process and app.busy
        generation=app.updater.generation
        app.net_button.invoke()
        assert network.blocked and app.updater.process is None
        assert app.updater.generation!=generation and not app.busy and app.item is None
        assert core.State(app.st.path.parent).data['offline']
        app.auto_check()
        app.check(True)
        app.install()
        assert app.updater.process is None and not app.busy
        for operation in [lambda:upgrade.check(force=True),lambda:upgrade.install(None),
                          lambda:network.guard('socket.connect',(None,('192.0.2.1',443))),
                          lambda:network.guard('urllib.Request',()),
                          lambda:network.local_path(r'\\example.invalid\share\test.mjb')]:
            try:operation()
            except (ValueError,PermissionError):continue
            raise AssertionError('network not blocked')
        assert app.st.decrypt(core.seal('离线',core.card(app.st.me),app.st.me))[1]=='离线'
        app.net_button.invoke()
        assert not network.blocked and not core.State(app.st.path.parent).data['offline']
    finally:
        app.updater.stop()
        network.worker=original
        network.blocked=False
    ok('offline switch, cancel worker, discard pending update, persistence and local use')

def search_tests(state,ok):
    from contactlist import search
    state.book['张小明'].pop('email',None)
    assert search(state.book,'zxm')==['张小明']
    for value in ('abc','@example.com','me@site..com','a b@test.org'):
        try:state.edit_contact('张小明','新姓名',value)
        except ValueError:continue
        raise AssertionError('invalid address saved')
    assert '新姓名' not in state.book
    state.edit_contact('张小明','张小明',' test@example.com ')
    book=core.State(state.path.parent).book
    for query in ['张明','小明','ZxM','zhangxiaoming','ｚｘｍ','EXAMPLE.com','张 test']:
        assert search(book,query)==['张小明'] and core.match(query,book) is None
    assert not search(book,'不存在') and search(book,'')==['张小明']
    assert search(dict(book,张明={}),'张明')==['张明','张小明']
    ok('manual fuzzy, pinyin, initials, email, legacy contacts and exact OCR isolation')

def run():
    from app import App
    report=Path(tempfile.gettempdir())/'mijian-selftest.log'
    with report.open('w',encoding='utf8') as log:
        try:
            def ok(s):print('OK',s,file=log,flush=True)
            with tempfile.TemporaryDirectory() as tmp:
                a=core.State(Path(tmp)/'a');b=core.State(Path(tmp)/'b')
                a.add('张小明',core.card(b.me))
                a=core.State(Path(tmp)/'a')
                assert core.match('张 小 明',a.book)=='张小明' and not core.match('张小',a.book)
                ok('DPAPI save/reload, contacts and exact name match')
                search_tests(a,ok)
                m=core.seal('测试☕️',a.book['张小明']['card'],a.me)
                assert b.decrypt(m)[1]=='测试☕️'
                for v,who in [(m,a.me),(m[:-4],b.me),(m[:72]+('A' if m[72]!='A' else 'B')+m[73:],b.me)]:
                    try:core.read(v,who)
                    except Exception:continue
                    raise AssertionError('accepted bad input')
                if not getattr(sys,'frozen',False):
                    vec=re.findall(r'"([^"]+)"',(Path(__file__).resolve().parent/'Vectors.swift').read_text(encoding='utf8'))
                    key=core.DH.import_x25519_private_key(bytes([17])*32)
                    assert vec[0]==core.card(key)
                    for v in vec[1:]:assert core.read(v,key)[0]=='明天下午三点见面。☕️'
                    ok('mobile fixtures')
                ok('HPKE auth, wrong recipient, tamper and truncation')
                assert upgrade.version('1.0.10')>upgrade.version('1.0.9')
                try:upgrade.verify(b'{}',b'not-a-signature')
                except ValueError:pass
                else:raise AssertionError('accepted bad update')
                ok('reject invalid signature')
                rotation_tests(a,b,m,ok)
                migration_tests(Path(tmp),ok)
                guest=core.State(Path(tmp)/'guest')
                guest.add('张小明',core.card(b.me))
                r=tk.Tk();r.withdraw();app=App(r,guest,True)
                for f in [app.mycard,app.contacts,app.settings,app.home]:f();r.update_idletasks()
                bar_tests(app,b,ok)
                chat_tests(app,b,ok)
                result_tests(app,ok)
                note_tests(app,ok)
                shortcut_tests(app,ok)
                startup_tests(ok)
                offline_tests(app,ok)
                r.destroy()
                ok('Tk windows, QR, tray imports')
                im=Image.new('RGB',(260,52),'white')
                ImageDraw.Draw(im).text((8,6),'张小明',fill='black',font=ImageFont.truetype('msyh.ttc',22))
                assert asyncio.run(desktop.recognize(im))=='张小明'
                ok('Windows OCR Chinese title')
                print('PASS',file=log)
        except Exception:
            traceback.print_exc(file=log);raise
if __name__=='__main__':run()
