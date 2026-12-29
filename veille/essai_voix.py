import os,sys
from veille import episode as ep, voix
from faster_whisper import WhisperModel
if __name__=="__main__":
    l,m=ep.charger("veille/episodes/"+sys.argv[1]); d="/tmp/voix"; os.makedirs(d,exist_ok=True)
    try:
        r=voix._gemini_tout(ep.phrases(l),m.get("prononciation",{}),d,sys.argv[3],sys.argv[2])
        voix.archiver(d,"veille/audition/"+sys.argv[1]+".voix.tar"); print("COMPLET",len(r),"douteuses",[x for x in r if x[1]<.9])
    except Exception as e: print("ECHEC",repr(e)[:600])
