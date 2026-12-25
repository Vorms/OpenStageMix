"""Pilote la fenêtre et prend des images. usage: gui.py <simulator/src> <sortie> """
import sys, os, time
src,out=sys.argv[1:3]; sys.path.insert(0,src); os.makedirs(out,exist_ok=True)
import tkinter as tk, interface, session
from pathlib import Path
cfg=Path(out)/"cfg.json"; cfg.unlink(missing_ok=True)
root=tk.Tk(); app=interface.Application(root,cfg)
errs=[]; root.report_callback_exception=lambda *a:(errs.append(a), sys.__excepthook__(*a))
def pump(s):
    t=time.monotonic()+s
    while time.monotonic()<t: root.update(); time.sleep(.02)
def until(f,s=15):
    t=time.monotonic()+s
    while not f():
        assert time.monotonic()<t, app.state_label["text"]; pump(.05)
def shot(n):
    root.lift(); pump(.4)
    try:
        from PIL import ImageGrab
        x,y=root.winfo_rootx(),root.winfo_rooty(); ImageGrab.grab((x,y,x+root.winfo_width(),y+root.winfo_height())).save(f"{out}/{n}.png")
    except Exception as e: print("image:",e)
    print(n,"|",app.state_label["text"],"|",app.detail_label["text"].replace("\n"," ; "),flush=True)
pump(.5); shot("1-depart")
app.start(); shot("2-sans-ip"); assert app.session is None
app.card_ip.set("127.0.0.1"); app.start(); until(lambda: app._details() if app.session else ""); app.stop(); until(lambda: app.session is None); shot("3-carte-arret")
app.mode.set(session.LOCAL_TEST); app._update_controls(); app.start(); until(lambda: app.session.counters.valid>4000); shot("4-essai")
app.stop(); until(lambda: app.session is None); shot("5-essai-arret")
app.mode.set(session.PTP_MASTER); app._update_controls(); app.start(); pump(1); shot("6-ptp-attente"); app.stop(); until(lambda: app.session is None); shot("7-ptp-arret-anticipe")
app.start(); until(lambda: app.session.counters.sent>1000); shot("8-ptp"); procs=app.session.processes
app.close(); t=time.monotonic()
while time.monotonic()-t<8:
    try: root.update(); time.sleep(.02)
    except tk.TclError: break
print("fermeture ok", [p.poll() for p in procs], "erreurs", len(errs)); assert not errs and all(p.poll()==0 for p in procs)
