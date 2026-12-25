"""Exécute les lancements VS Code tels quels et montre leur fin."""
import json, subprocess, sys, time, re, os
os.environ["PYTHONUNBUFFERED"]="1"; os.environ["PYTHONIOENCODING"]="utf8"
root=sys.argv[1]; d=json.load(open(root+"/.vscode/launch.json",encoding="utf8")); by={c["name"]:c for c in d["configurations"]}
def go(c,ip="127.0.0.1",extra=()):
    a=[x.replace("${config:openstagemix.ipCarte}",ip) for x in c["args"]]
    return subprocess.Popen([sys.executable,c["program"].replace("${workspaceFolder}",root),*a,*extra],cwd=root,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf8")
def show(n,p): print("==",n,"\n"+"\n".join(p.communicate(timeout=80)[0].splitlines()[-6:]),"\ncode",p.returncode,flush=True)
c=[by[n] for n in d["compounds"][0]["configurations"]]; ps=[go(x) for x in c]
for x,p in zip(c,ps): show(x["name"],p)
n=[k for k in by if k[0].isdigit()]
show(n[0]+" sans adresse",go(by[n[0]],"ADRESSE_DE_LA_CARTE"))
show(n[0],go(by[n[0]],extra=["--seconds","5"]))
show(n[1],go(by[n[1]],extra=["--seconds","5"]))
m=go(by[n[3]],extra=["--seconds","16"]); s=go(by[n[2]],extra=["--seconds","10"]); show(n[2],s); show(n[3],m)
