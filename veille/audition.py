# -*- coding: utf-8 -*-
"""Audition : le même passage dit par plusieurs voix (branche d'essai seulement)."""
import base64, json, os, subprocess, sys, time
import requests
D="veille/audition"; os.makedirs(D,exist_ok=True)
L=["Va jusque-là. Laisse derrière toi le bruit, les cris, les seaux. Avance vers l'arrière, à petits pas.","Il y a de la place à côté de lui. Il y a un bout de coussin.","Pose ta tête.","Le bois bouge un peu, sous toi. Ce n'est rien. C'est l'eau qui porte.","Seigneur du grand calme, dis à notre esprit ce que tu as dit à la mer.","Dis-le sans colère, comme on parle à un enfant agité.","Et si quelqu'un, ce soir, n'arrive pas à dormir, reste assis près de lui jusqu'au matin."]
STYLE="very soft, tender and intimate, like a loving parent lulling a tired child to sleep; slow, warm, hushed, unhurried"
K=os.environ.get("GEMINI_API_KEY",""); B="https://generativelanguage.googleapis.com/v1beta"; H={"x-goog-api-key":K,"Content-Type":"application/json"}
log=[]
def dire(s): print(s,flush=True); log.append(s)
def sauver(b,nom):
    open("/tmp/x.bin","wb").write(b)
    e=[] if b[:4]==b"RIFF" else ["-f","s16le","-ar","24000","-ac","1"]
    subprocess.run(["ffmpeg","-v","error","-y",*e,"-i","/tmp/x.bin","-ac","1","-c:a","flac",f"{D}/{nom}.flac"],check=True)
def gem(modele,voix):
    t=" <long pause> ".join(L); t0=time.time()
    r=requests.post(B+"/interactions",headers=H,timeout=240,json={"model":modele,"input":[{"type":"user_input","content":[{"type":"text","text":t,"annotations":[{"type":"speech_metadata","style":STYLE}]}]}],"response_format":{"type":"audio"},"generation_config":{"speech_config":[{"voice":voix}]}})
    if r.status_code!=200: dire(f"{modele} {voix} : HTTP {r.status_code} {r.text[:700]}"); return False
    j=r.json(); a=[c for s in j.get("steps",[]) for c in (s.get("content") or []) if c.get("type")=="audio"]
    if not a: dire(f"{modele} {voix} : pas d'audio {str(j)[:400]}"); return False
    sauver(base64.b64decode(a[-1]["data"]),f"{modele}-{voix}"); dire(f"{modele} {voix} : ok en {time.time()-t0:.0f} s, usage {j.get('usage')}"); return True
r=requests.get(B+"/models",params={"pageSize":300},headers=H,timeout=60)
dire("modèles voix : "+", ".join(m["name"] for m in r.json().get("models",[]) if "tts" in m["name"]) if r.ok else r.text[:300])
for v in("Achernar","Sulafat","Vindemiatrix","Algieba"):
    try: gem("gemini-3.8-flash-tts",v)
    except Exception as e: dire(f"{v} : {e}")
    time.sleep(8)
for m in("gemini-3.8-flash-lite-tts","gemini-3.1-flash-tts-preview"):
    try: gem(m,"Sulafat")
    except Exception as e: dire(f"{m} : {e}")
    time.sleep(8)
import edge_tts
for v in("fr-FR-VivienneMultilingualNeural","fr-FR-RemyMultilingualNeural"):
    try:
        P=[]
        for i,x in enumerate(L):
            f=f"/tmp/{v}{i}.mp3"; edge_tts.Communicate(x,v,rate="-20%",pitch="-4Hz").save_sync(f); P.append(f)
        subprocess.run(["ffmpeg","-v","error","-y",*sum([["-i",p] for p in P],[]),"-filter_complex","".join(f"[{i}]apad=pad_dur=1.6[a{i}];" for i in range(len(P)))+"".join(f"[a{i}]" for i in range(len(P)))+f"concat=n={len(P)}:v=0:a=1","-ac","1","-c:a","flac",f"{D}/edge-{v[6:14]}.flac"],check=True); dire(v+" : ok")
    except Exception as e: dire(f"{v} : {e}")
open(f"{D}/journal.txt","w").write("\n".join(log))
