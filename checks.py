"""Integration smoke test with temporary identities. Does not read WeChat or the clipboard."""
import asyncio,sys,tempfile,re,traceback
from pathlib import Path
import tkinter as tk
from PIL import Image,ImageDraw,ImageFont
import desktop,core,upgrade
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
                r=tk.Tk();r.withdraw();app=App(r,a,True)
                for f in [app.mycard,app.contacts,app.settings,app.home]:f();r.update_idletasks()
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
