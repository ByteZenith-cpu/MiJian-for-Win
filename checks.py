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
    assert a.book['张小明']==dict(card=new,verified=False)
    fresh=core.seal('新的名片',new,a.me)
    assert b.decrypt(fresh)[1]=='新的名片'
    assert a.decrypt(core.seal('回复',core.card(a.me),b.me))[0]=='张小明 · 待核对'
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
    sent=[]
    app.copy=sent.append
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
    swapped=dict(B='Ctrl+Alt+C',C='Ctrl+Alt+B',T=sc.OFF,S='Shift+Enter')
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
                guest=core.State(Path(tmp)/'guest')
                guest.add('张小明',core.card(b.me))
                r=tk.Tk();r.withdraw();app=App(r,guest,True)
                for f in [app.mycard,app.contacts,app.settings,app.home]:f();r.update_idletasks()
                bar_tests(app,b,ok)
                chat_tests(app,b,ok)
                shortcut_tests(app,ok)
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
