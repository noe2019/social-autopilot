"""Décors animés : 24 s en boucle parfaite, dessinés par le code (aucune image extérieure).
Un décor = un ciel (CIELS) + des figures (FIGURES) + une graine qui change le relief."""
import math

import cairocffi as C
import cv2
import numpy as np
W,H=1920,1080; N=720; FPS=30
def hx(h): return np.array([int(h[i:i+2],16) for i in (0,2,4)],float)
def noise1(n,seed,oct=((420,1),(170,.42),(70,.16),(26,.06),(9,.02))):
    r=np.random.default_rng(seed); x=np.arange(n); y=np.zeros(n)
    for wl,a in oct:
        k=int(n/wl)+4; p=r.uniform(-1,1,k); u=x/wl+r.random(); i=u.astype(int); f=u-i; f=f*f*(3-2*f); y+=a*(p[i]*(1-f)+p[i+1]*f)
    return y
def noise2(w,h,cell,seed):
    r=np.random.default_rng(seed); o=np.zeros((h,w),np.float32); a=1;tot=0
    for k in range(4):
        cx,cy=cell[0]/2**k,cell[1]/2**k
        g=r.random((int(h/cy)+3,int(w/cx)+3)).astype(np.float32); o+=a*cv2.resize(g,(w,h),interpolation=cv2.INTER_CUBIC); tot+=a; a*=.5
    return o/tot
def sky(stops):
    ys=[s[0]*H for s in stops]; c=np.array([hx(s[1]) for s in stops]); y=np.arange(H)
    g=np.stack([np.interp(y,ys,c[:,i]) for i in range(3)],1); return np.repeat(g[:,None,:],W,1)
def glow(img,cx,cy,rx,ry,col,a):
    y,x=np.mgrid[0:H,0:W]; d=((x-cx)/rx)**2+((y-cy)/ry)**2; m=np.exp(-d)[...,None]*a; return img*(1-m)+hx(col)*m
class Layer:
    def __init__(s): s.s=C.ImageSurface(C.FORMAT_ARGB32,W,H); s.c=C.Context(s.s)
    def rgba(s):
        b=np.frombuffer(s.s.get_data(),np.uint8).reshape(H,W,4).astype(np.float32); return b[...,[2,1,0]],b[...,3:]/255
def over(img,l): c,a=l.rgba(); return img*(1-a)+c
def ridge(c,y0,amp,seed,top,bot,oct=None,slope=0):
    y=y0+amp*noise1(W+1,seed,*( [oct] if oct else []))+slope*(np.arange(W+1)-W/2)/W
    c.move_to(0,H); [c.line_to(x,y[x]) for x in range(0,W+1,3)]; c.line_to(W,H); c.close_path()
    g=C.LinearGradient(0,y0-amp,0,min(H,y0+330)); g.add_color_stop_rgb(0,*hx(top)/255); g.add_color_stop_rgb(1,*hx(bot)/255); c.set_source(g); c.fill(); return y
def rgb(c,h,a=1): c.set_source_rgba(*(hx(h)/255),a)
def sleeper(c,x,y,s,body,rim,stone):
    c.save(); c.translate(x,y); c.scale(s,s)
    rgb(c,stone); c.move_to(-128,6); c.curve_to(-134,-16,-120,-30,-98,-31); c.curve_to(-76,-33,-62,-24,-58,-8); c.line_to(-56,8); c.close_path(); c.fill()
    def shape():
        c.move_to(-52,10); c.curve_to(-60,-18,-48,-40,-22,-44); c.curve_to(6,-49,30,-38,58,-40); c.curve_to(84,-46,100,-60,122,-56)
        c.curve_to(146,-50,160,-30,186,-20); c.curve_to(208,-14,216,-6,218,10); c.close_path()
    rgb(c,body); c.arc(-70,-42,19,0,7); c.fill(); c.move_to(-60,-55); c.curve_to(-40,-52,-30,-46,-22,-42); c.line_to(-40,-12); c.curve_to(-54,-18,-60,-26,-64,-30); c.close_path(); c.fill()
    shape(); c.fill()
    c.set_line_width(2.2); c.set_line_cap(1); rgb(c,rim,.75)
    c.arc(-70,-42,19,math.pi*1.02,math.pi*1.8); c.stroke()
    c.move_to(-50,-32); c.curve_to(-44,-42,-30,-44,-22,-45); c.curve_to(6,-50,30,-39,58,-41); c.curve_to(84,-47,100,-61,122,-57); c.curve_to(146,-51,160,-31,186,-21); c.stroke()
    rgb(c,rim,.35); c.move_to(-120,-24); c.curve_to(-114,-30,-104,-32,-98,-32); c.curve_to(-92,-32,-90,-32,-88,-32); c.stroke()
    rgb(c,rim,.16); c.set_line_width(1.6)
    for a,b in((-10,-42),(36,-39),(96,-54),(140,-50)): c.move_to(a,b+4); c.curve_to(a+8,b+20,a+2,b+30,a+14,b+46); c.stroke()
    c.restore()
def walker(c,x,y,s,col,rim):
    c.save(); c.translate(x,y); c.scale(s,s); rgb(c,col)
    c.arc(0,-92,9,0,7); c.fill()
    c.move_to(-9,-84); c.curve_to(-17,-60,-19,-30,-21,-5); c.line_to(19,-5); c.curve_to(15,-34,14,-62,8,-84); c.close_path(); c.fill()
    c.arc(-16,-66,12,0,7); c.fill(); c.rectangle(-11,-8,7,9); c.rectangle(5,-8,7,9); c.fill()
    c.set_line_width(3); c.move_to(27,2); c.line_to(22,-88); c.stroke(); c.set_line_width(5); c.move_to(8,-72); c.line_to(23,-58); c.stroke()
    c.set_line_width(1.6); rgb(c,rim,.8); c.arc(0,-92,9,-1.4,1); c.stroke(); c.move_to(9,-82); c.curve_to(14,-62,16,-34,20,-6); c.stroke(); c.restore()
def tent(c,x,y,s,col,lit):
    c.save(); c.translate(x,y); c.scale(s,s); rgb(c,col); c.move_to(-90,0); c.curve_to(-60,-22,-40,-44,-26,-58); c.curve_to(-10,-46,8,-48,22,-62); c.curve_to(40,-44,66,-22,96,0); c.close_path(); c.fill()
    if lit:
        g=C.RadialGradient(0,-6,2,0,-6,40); g.add_color_stop_rgba(0,1,.78,.42,.95); g.add_color_stop_rgba(1,.8,.4,.15,.0); c.move_to(-16,0); c.line_to(-3,-44); c.line_to(13,0); c.close_path(); c.set_source(g); c.fill()
    c.restore()
def standing(c,x,y,s,col,rim):
    c.save(); c.translate(x,y); c.scale(s,s); rgb(c,col); c.set_line_join(1)
    P=[(-40,8),(-37,-34),(-41,-62),(-33,-98),(-22,-109),(-15,-124),(6,-130),(20,-121),(27,-101),(37,-86),(34,-52),(41,-22),(39,8)]
    c.move_to(*P[0]); [c.line_to(*p) for p in P[1:]]; c.close_path(); c.fill_preserve(); c.set_line_width(5); c.stroke()
    rgb(c,rim,.8); c.set_line_width(2.4); c.set_line_cap(1); c.move_to(-14,-127); [c.line_to(a+(2 if a>0 else 0),b-2) for a,b in P[6:12]]; c.stroke()
    rgb(c,rim,.22); c.set_line_width(1.6); c.move_to(4,-126); c.line_to(9,-96); c.line_to(2,-70); c.stroke(); c.move_to(24,-60); c.line_to(16,-34); c.stroke()
    rgb(c,col); [ (c.arc(a,3,r,0,7),c.fill()) for a,r in((-52,10),(-66,6),(54,9),(70,5)) ]
    c.restore()
def _ligne(c,col,a,w,*pts):
    rgb(c,col,a); c.set_line_width(w); c.set_line_cap(1); c.set_line_join(1); c.move_to(*pts[0]); [c.line_to(*p) for p in pts[1:]]; c.stroke()
def assis(c,x,y,s,col,rim):
    c.save(); c.translate(x,y); c.scale(s,s); rgb(c,col)
    c.arc(-6,-78,14,0,7); c.fill()
    c.move_to(-20,-70); c.curve_to(-40,-52,-46,-20,-48,4); c.line_to(52,4); c.curve_to(56,-14,44,-34,30,-36); c.curve_to(20,-44,12,-60,4,-68); c.close_path(); c.fill()
    rgb(c,rim,.8); c.set_line_width(2); c.set_line_cap(1); c.arc(-6,-78,14,-1.9,.6); c.stroke(); c.move_to(7,-66); c.curve_to(14,-56,20,-44,30,-37); c.curve_to(44,-34,55,-14,52,2); c.stroke(); c.restore()
def debout(c,x,y,s,col,rim):
    c.save(); c.translate(x,y); c.scale(s,s); rgb(c,col); c.arc(0,-122,12,0,7); c.fill()
    c.move_to(-12,-112); c.curve_to(-22,-78,-24,-36,-28,3); c.line_to(26,3); c.curve_to(22,-40,20,-80,11,-112); c.close_path(); c.fill()
    rgb(c,rim,.8); c.set_line_width(2); c.set_line_cap(1); c.arc(0,-122,12,-1.5,1); c.stroke(); c.move_to(12,-110); c.curve_to(20,-80,22,-40,26,0); c.stroke(); c.restore()
def arbre(c,x,y,s,col,rim):
    c.save(); c.translate(x,y); c.scale(s,s); rgb(c,col); c.move_to(-13,5); c.curve_to(-6,-50,-12,-90,-4,-130); c.line_to(8,-130); c.curve_to(4,-90,10,-50,16,5); c.close_path(); c.fill()
    r=np.random.default_rng(6)
    for a,b in((-60,-168),(60,-176)): c.set_line_width(7); c.move_to(2,-108); c.curve_to(a*.4,-130,a*.7,b+30,a,b); c.stroke()
    for _ in range(46):
        t=r.uniform(0,6.28); q=r.uniform(0,1)**.5; c.save(); c.translate(120*q*math.cos(t),-188+44*q*math.sin(t)); c.scale(1.5,.8); c.arc(0,0,r.uniform(13,26),0,7); c.restore(); c.fill()
    rgb(c,rim,.35); c.set_line_width(2)
    for a in(-96,-52,-6,44,92): c.save(); c.translate(a,-214+abs(a)*.16); c.scale(1.5,.8); c.arc(0,8,20,3.7,5.6); c.restore(); c.stroke()
    c.restore()
def palmier(c,x,y,s,col,rim):
    c.save(); c.translate(x,y); c.scale(s,s); rgb(c,col); c.move_to(-9,5); c.curve_to(-2,-70,8,-140,26,-212); c.line_to(36,-210); c.curve_to(20,-140,12,-70,11,5); c.close_path(); c.fill()
    for a in(-172,-150,-120,-60,-30,-6,14,166):
        t=math.radians(a); ex,ey=31+120*math.cos(t),-212+96*math.sin(t)+34; mx,my=31+70*math.cos(t),-212+92*math.sin(t)-14
        c.move_to(31,-212); c.curve_to(mx,my-12,mx,my-12,ex,ey); c.curve_to(mx,my+15,mx,my+15,31,-206); c.close_path(); c.fill()
    _ligne(c,rim,.4,2,(34,-206),(20,-120),(13,-30)); c.restore()
def barque(c,x,y,s,col,rim):
    c.save(); c.translate(x,y); c.scale(s,s); rgb(c,col); c.move_to(-128,-30); c.curve_to(-92,8,-64,16,0,16); c.curve_to(64,16,96,8,134,-36); c.curve_to(92,-14,-84,-10,-128,-30); c.close_path(); c.fill()
    c.set_line_width(6); c.move_to(4,-14); c.line_to(4,-206); c.stroke(); c.move_to(10,-198); c.curve_to(84,-150,96,-90,82,-40); c.line_to(10,-34); c.close_path(); c.fill()
    for a in(-70,-44): c.arc(a,-34,9,0,7); c.fill(); c.move_to(a-12,-12); c.curve_to(a-12,-30,a+12,-30,a+12,-12); c.fill()
    rgb(c,rim,.7); c.set_line_width(2); c.move_to(10,-198); c.curve_to(84,-150,96,-90,82,-42); c.stroke(); c.move_to(-124,-28); c.curve_to(-84,-10,92,-13,130,-34); c.stroke(); c.restore()
def colonnes(c,x,y,s,col,rim):
    c.save(); c.translate(x,y); c.scale(s,s); rgb(c,col); c.rectangle(-190,-10,380,18); c.fill(); c.rectangle(-180,-222,360,24); c.fill(); c.move_to(-192,-222); c.line_to(0,-286); c.line_to(192,-222); c.close_path(); c.fill()
    for a in(-150,-90,-30,30,90,150): rgb(c,col); c.rectangle(a-13,-200,26,194); c.fill(); _ligne(c,rim,.45,2,(a+12,-196),(a+12,-12))
    _ligne(c,rim,.6,2,(0,-286),(192,-222)); c.restore()
def ville(c,x,y,s,col,rim):
    c.save(); c.translate(x,y); c.scale(s,s); r=np.random.default_rng(12); rgb(c,col); c.rectangle(-300,-62,600,70); c.fill()
    for a in range(-300,300,24): c.rectangle(a,-72,13,12)
    c.fill()
    for a in(-286,-20,262): c.rectangle(a,-112,46,118); c.fill()
    B=[(int(a),int(r.integers(44,86)),int(r.integers(86,168))) for a in range(-240,232,46)]
    for a,w,h in B: c.rectangle(a,-h,w,h); c.fill()
    for a,w,h in B:
        if r.random()<.62: rgb(c,'f2b765',.85); c.rectangle(a+int(r.integers(10,w-14)),-h+14,6,10); c.fill()
    c.restore()
def roseaux(c,x,y,s,col,rim):
    c.save(); c.translate(x,y); c.scale(s,s); r=np.random.default_rng(3)
    for _ in range(58):
        a=r.normal(0,95); h=r.uniform(80,190); b=r.normal(10,14); rgb(c,col); c.set_line_width(3.4); c.move_to(a,6); c.curve_to(a,-h*.5,a+b*.4,-h*.8,a+b,-h); c.stroke()
        if r.random()<.45: c.save(); c.translate(a+b,-h); c.rotate(.12); c.scale(1,3.6); c.arc(0,0,5.2,0,7); c.restore(); c.fill()
        elif r.random()<.3: _ligne(c,rim,.35,1.5,(a+b*.7,-h*.85),(a+b,-h))
    c.restore()
def puits(c,x,y,s,col,rim):
    c.save(); c.translate(x,y); c.scale(s,s); rgb(c,col); c.rectangle(-52,-46,104,52); c.fill(); c.save(); c.translate(0,-46); c.scale(1,.2); c.arc(0,0,58,0,7); c.restore(); c.fill()
    c.set_line_width(7); c.move_to(-46,-46); c.line_to(-46,-132); c.line_to(46,-132); c.line_to(46,-46); c.stroke(); c.set_line_width(2); c.move_to(0,-132); c.line_to(0,-80); c.stroke(); c.rectangle(-9,-82,18,20); c.fill()
    _ligne(c,rim,.6,2,(49,-130),(49,-50)); c.restore()
def brebis(c,x,y,s,col,rim):
    c.save(); c.translate(x,y); c.scale(s,s); r=np.random.default_rng(8)
    for a,q in((-130,.8),(-62,1),(10,.86),(78,1.05),(150,.8)):
        c.save(); c.translate(a,4); c.scale(q,q); rgb(c,col)
        for u,v,w in((-15,-20,12),(0,-24,14),(15,-20,12),(27,-26,8)): c.arc(u,v,w,0,7); c.fill()
        for u in(-14,-4,8,17): c.rectangle(u,-12,3.5,13)
        c.fill(); rgb(c,rim,.5); c.set_line_width(1.8); c.arc(0,-24,14,3.8,5.6); c.stroke(); c.restore()
    c.restore()
def tombeau(c,x,y,s,col,rim):
    c.save(); c.translate(x,y); c.scale(s,s); rgb(c,col); c.move_to(-210,8); c.curve_to(-190,-90,-120,-168,-20,-176); c.curve_to(90,-182,176,-110,214,8); c.close_path(); c.fill()
    g=C.RadialGradient(-10,-40,4,-10,-40,70); g.add_color_stop_rgba(0,1,.9,.66,.9); g.add_color_stop_rgba(1,.9,.66,.34,.12); c.move_to(-52,8); c.line_to(-52,-46); c.curve_to(-48,-96,30,-96,34,-46); c.line_to(34,8); c.close_path(); c.set_source(g); c.fill()
    rgb(c,col); c.arc(92,-44,52,0,7); c.fill(); rgb(c,rim,.6); c.set_line_width(2); c.arc(92,-44,52,3.6,5.6); c.stroke(); c.restore()
def feu(c,x,y,s,col,rim):
    c.save(); c.translate(x,y); c.scale(s,s); _ligne(c,col,1,9,(-30,2),(26,-10)); _ligne(c,col,1,9,(-26,-10),(30,2)); c.restore()
def lampe(c,x,y,s,col,rim):
    c.save(); c.translate(x,y); c.scale(s,s); rgb(c,col); c.rectangle(-4,-86,8,88); c.fill(); c.rectangle(-22,-2,44,6); c.fill(); c.move_to(-30,-98); c.curve_to(-26,-80,22,-80,34,-102); c.curve_to(12,-94,-16,-94,-30,-98); c.close_path(); c.fill(); c.restore()
FIGURES=dict(dormeur=lambda c,x,y,s,d,r:sleeper(c,x,y+10,s,d,r,'1b2338'),marcheur=walker,assis=assis,debout=debout,tentes=lambda c,x,y,s,d,r:[tent(c,x+a*s,y+8,q*s,d,1) for a,q in((-150,.62),(0,.8),(140,.55))],
  pierre=standing,arbre=arbre,palmier=palmier,barque=barque,colonnes=colonnes,ville=ville,roseaux=roseaux,puits=puits,brebis=brebis,tombeau=tombeau,feu=feu,lampe=lampe)
FLAMMES={'feu':(0,-22,1.),'lampe':(32,-112,.45)}      # (dx, dy, taille) de la lueur vivante
LOIN={'tentes','ville','colonnes'}                    # posées sur la 2e ligne de collines
def grass(c,ys,seed,n,col,x0=0,x1=W,hh=26):
    r=np.random.default_rng(seed); rgb(c,col); c.set_line_width(1.7)
    for _ in range(n):
        x=r.integers(x0,x1); h=r.uniform(.4,1)*hh; b=r.normal(4,7); y=ys[x]+3; c.move_to(x,y); c.curve_to(x,y-h*.5,x+b*.4,y-h*.8,x+b,y-h); c.stroke()
CIELS={
'soir':dict(sky=[(0,'0a0f24'),(.45,'1a2145'),(.72,'3a3358')],stars=420,sa=.75,moon=(1430,250,44),g=[(960,800,1100,240,'5a4668',.5)],r=[(735,60,3,'2a2947','1d1d36'),(800,50,5,'1c1c34','13132a'),(905,34,8,'0f1020','07080f')],mist=.10,mc='8a86b8'),
'couchant':dict(sky=[(0,'232043'),(.35,'5b3557'),(.6,'a8573f'),(.74,'dc9a58')],stars=60,sa=.35,moon=None,g=[(1330,760,620,230,'f4c27c',.75)],r=[(735,60,11,'7a4348','4d2c42'),(800,46,12,'4a2a40','2c1c34'),(890,60,14,'1c1226','0b0812')],mist=.10,mc='f0b07a'),
'heure_bleue':dict(sky=[(0,'10142f'),(.42,'2a2e58'),(.66,'5f4a6b'),(.76,'9a6a68')],stars=240,sa=.6,moon=(470,210,30),g=[(1330,810,760,170,'c98a72',.45)],r=[(745,62,21,'3a3456','28264a'),(810,46,22,'242240','17172f'),(900,44,24,'0f0f20','06070f')],mist=.13,mc='a49ac8'),
'nuit':dict(sky=[(0,'050817'),(.5,'0e1633'),(.76,'1f2a4e')],stars=900,sa=1,moon=(1500,190,34),g=[(960,840,1200,170,'34436f',.45)],r=[(765,52,31,'17203f','10172f'),(825,38,32,'0e1429','090e1e'),(925,26,34,'0a0e1c','04060c')],mist=.09,mc='7f95c8'),
'voie_lactee':dict(sky=[(0,'03050f'),(.5,'0a1029'),(.8,'172143')],stars=1500,sa=1,moon=None,milky=.5,g=[(700,900,1200,150,'2a3a66',.4)],r=[(835,44,41,'10182f','0a1020'),(885,30,42,'0a0f1f','060913'),(965,22,44,'070a14','030409')],mist=.08,mc='6f88c0'),
'nuit_doree':dict(sky=[(0,'070a1c'),(.5,'121b3c'),(.78,'28335a')],stars=1000,sa=.9,moon=None,g=[(1240,820,420,200,'c9a96a',.25)],r=[(775,50,51,'1b2443','131a33'),(835,36,52,'10172d','0a0f20'),(930,26,34,'0b0f1d','04060c')],mist=.09,mc='b8a988'),
'nuit_lumiere':dict(sky=[(0,'0c1024'),(.5,'1c2446'),(.78,'3b3f60')],stars=700,sa=.8,moon=None,g=[(1240,820,560,300,'e0bd78',.42),(1330,0,520,360,'e6cf9a',.28)],r=[(775,50,51,'2a2f4c','1a203a'),(835,36,52,'171d33','0d1223'),(930,26,34,'0e111e','05070d')],mist=.12,mc='d8c090'),
'aube_froide':dict(sky=[(0,'0b1530'),(.45,'1d3553'),(.74,'4b6b7c')],stars=260,sa=.55,moon=(360,560,26),g=[(1400,790,900,130,'9fb3a8',.4)],r=[(755,54,61,'274058','1c3047'),(820,40,62,'172a3e','0f1d2e'),(925,26,34,'0b1520','04080d')],mist=.17,mc='a8c4cc'),
'aurore':dict(sky=[(0,'1c2c4e'),(.4,'4a5676'),(.62,'8d7678'),(.75,'c99d78')],stars=50,sa=.3,moon=None,g=[(1420,775,640,190,'eec48e',.6)],r=[(755,54,61,'6b5f72','4a4760'),(820,40,62,'3a3750','25253c'),(925,26,34,'181624','08080f')],mist=.16,mc='f0d0b0'),
'nuit_sombre':dict(sky=[(0,'03050f'),(.5,'081024'),(.78,'111b36')],stars=600,sa=.6,moon=(1480,240,30),g=[],r=[(765,52,61,'0c1326','080d1b'),(825,38,62,'080c18','05080f'),(925,26,34,'05070d','020306')],mist=.06,mc='6078a8'),
'orage':dict(sky=[(0,'0a0d14'),(.45,'1a212c'),(.76,'34404a')],stars=0,sa=0,moon=None,g=[(500,700,700,260,'4d5b66',.35)],r=[(765,46,71,'1c252e','121921'),(830,34,72,'10171e','0a0f14'),(925,26,34,'090d12','030507')],mist=.26,mc='7d8f9c'),
}
# couleur du liseré des figures, position et largeur du texte par ciel
LISERE=dict(soir='c9a46a',couchant='f4b878',heure_bleue='d3a7a0',nuit='9fb2dc',voie_lactee='7f95c8',nuit_doree='e8c88c',nuit_lumiere='e8c88c',aube_froide='a9c6cc',aurore='ffd9a0',nuit_sombre='41557f',orage='8fa3b3')
TEXTE=dict(soir=800,couchant=960,heure_bleue=1130,nuit=840,voie_lactee=900,nuit_doree=960,nuit_lumiere=860,aube_froide=1000,aurore=1000,nuit_sombre=840,orage=960)
def spr(r,soft):
    n=int(r*6)|1; y,x=np.mgrid[:n,:n]-(n//2); d=np.hypot(x,y); return np.exp(-(d/r)**2*soft)
def build(spec):
    s=dict(CIELS[spec['ciel']]); G=int(spec.get('graine',0)); seed=abs(sum(map(ord,spec['ciel'])))+97*G; rim=LISERE[spec['ciel']]; eau=spec.get('eau')
    if G: s['r']=[(y0,amp,sd+1000*G,t,b) for y0,amp,sd,t,b in s['r']]
    img=sky(s['sky'])
    if s.get('milky'):
        n=noise2(W,H,(260,200),7); y,x=np.mgrid[0:H,0:W]; d=(y-(1000-.55*x))/190.; m=np.exp(-d*d)*np.clip((n-.32)*2,0,1)*s['milky']; m*=1-.55*np.exp(-(d*3.2+(n-.5)*5)**2); img=img+m[...,None]*np.array([74,84,122.])
    for g in s['g']: img=glow(img,*g)
    if s['moon']:
        mx,my,mr=s['moon']; img=glow(img,mx,my,mr*5,mr*5,'c8cfe6',.22)
        l=Layer(); rgb(l.c,'ece6d2'); l.c.arc(mx,my,mr,0,7); l.c.fill(); l.c.set_operator(C.OPERATOR_DEST_OUT); l.c.set_source_rgba(0,0,0,.93); l.c.arc(mx-mr*.42,my-mr*.16,mr*.93,0,7); l.c.fill(); img=over(img,l)
    r=np.random.default_rng(seed); stars=[]
    for _ in range(s['stars']):
        x,y=r.uniform(0,W),r.uniform(0,1)**1.25*800; mag=r.pareto(2.2); rad=min(.75+.38*mag,2.6); a=min(.28+.33*mag,1)*s['sa']*(1-(y/860)**2.2)
        if s['moon'] and math.hypot(x-s['moon'][0],y-s['moon'][1])<s['moon'][2]*1.8: continue
        stars.append((x,y,rad,a,[(255,240,215),(225,233,255),(255,255,250)][r.integers(3)],int(r.integers(2,8)),r.uniform(0,6.28),r.uniform(.1,.55)))
    bg=img.astype(np.float32)
    for x,y,rad,a,col,*_ in stars:
        k=spr(rad,1.); n=k.shape[0]; X,Y=int(x)-n//2,int(y)-n//2
        if X<0 or Y<0 or X+n>W or Y+n>H: continue
        bg[Y:Y+n,X:X+n]+=(k[...,None]*a*.72*np.array(col))
    # avant-plan : terres, figures (3 plans)
    lays=[]; ys=None; flammes=[]; figs=spec.get('figures',[])
    for k,(y0,amp,sd,t,b) in enumerate(s['r']):
        l=Layer(); dark=s['r'][2][3]
        if eau and k==1:                              # étendue d'eau à la place des collines moyennes
            g=C.LinearGradient(0,800,0,H); g.add_color_stop_rgb(0,*(hx(s['sky'][-1][1])*.62)/255); g.add_color_stop_rgb(1,*hx(b)/255); l.c.set_source(g); l.c.rectangle(0,800,W,H); l.c.fill(); ys=np.full(W+1,800.)
        else: ys=ridge(l.c,y0+(75 if eau and k==2 else 0),amp,sd,t,b)
        if k==2: grass(l.c,ys,seed,420,dark,hh=22)
        for nom,x,sc in figs:
            plan=1 if nom in LOIN or (eau and nom=='barque') else 2
            if plan!=k: continue
            x=int(x); y=ys[min(max(x,0),W)]+(60 if nom=='barque' else 5); FIGURES[nom](l.c,x,y,float(sc),dark if k==2 else b,rim)
            if nom in FLAMMES: dx,dy,q=FLAMMES[nom]; flammes.append((x+dx*sc,y+dy*sc,q*sc))
        lays.append(l.rgba())
    s['ladder']=spec.get('echelle',0); s['flammes']=flammes; s['eau']=eau
    return s,bg,stars,lays
def frames(spec):
    s,bg,stars,lays=build(spec); rr=np.random.default_rng(77)
    dash=[(int(rr.integers(0,W-160)),int(815+190*rr.random()**1.4),int(rr.integers(30,150)),int(rr.integers(1,6)),rr.uniform(0,6.28)) for _ in range(150)] if s['eau'] else []
    lueurs=[(int(x),int(y),cv2.resize(spr(26,1.).astype(np.float32),None,fx=q*1.9,fy=q*1.9),spr(max(3.,9*q),.8).astype(np.float32),q) for x,y,q in s['flammes']]
    fg=np.zeros((H,W,3),np.float32); al=np.ones((H,W,1),np.float32) # compositing prémultiplié
    base8=np.clip(bg,0,255)
    M=noise2(W+700,420,(520,90),5); M=np.clip((M-.36)*2.4,0,1); env=np.sin(np.linspace(0,np.pi,420))[:,None]**1.5; M=(M*env).astype(np.float32); mc=hx(s['mc']).astype(np.float32)
    dith=np.random.default_rng(1).uniform(-.5,.5,(H,W,1)).astype(np.float32)
    # sprites scintillants
    tw=[(int(x),int(y),spr(r,1.),a,np.array(c,np.float32),n,p,d) for x,y,r,a,c,n,p,d in stars if r>.95 and a>.2]
    lad=s.get('ladder')
    if lad:
        bx,by,tx,ty=1230,905,1352,-30; r=np.random.default_rng(9); l=Layer(); c=l.c; c.set_operator(C.OPERATOR_ADD)
        def P(u,side): # perspective : plus étroit en haut
            w=74*(1-u)**1.15+9; e=u; return bx+(tx-bx)*e+side*w, by+(ty-by)*e
        for side in(-1,1):
            c.move_to(*P(0,side)); [c.line_to(*P(u,side)) for u in np.linspace(0,1,60)]
            for lw,a in((13,.05),(6,.12),(2.2,.6)): c.set_line_width(lw); c.set_source_rgba(1,.86,.6,a*lad); c.stroke_preserve()
            c.new_path()
        u=.02; st=.036
        while u<.985:
            for lw,a in((8,.07),(1.9,.55)): c.set_line_width(lw*(1-.6*u)); c.set_source_rgba(1,.88,.64,a*lad*(1-.35*u)); c.move_to(*P(u,-1)); c.line_to(*P(u,1)); c.stroke()
            u+=st*(1-.55*u)
        LR,_=l.rgba(); LB=cv2.resize(cv2.GaussianBlur(cv2.resize(LR,(W//4,H//4),interpolation=cv2.INTER_AREA),(0,0),9),(W,H))*1.6
        fade=np.clip((np.arange(H)[:,None,None])/260.,.12,1).astype(np.float32); LR=(LR*fade).astype(np.float32); LB=(LB*fade).astype(np.float32); LL=np.clip(LR+LB,0,255)
        parts=[(r.uniform(0,1),1 if k%2 else -1,r.uniform(-.8,.8),r.uniform(2.6,5.2),r.uniform(.5,1)) for k in range(int(34*lad)+6)]
    for f in range(N):
        t=f/N; im=base8.copy()
        for x,y,k,a,c,n,p,d in tw:
            m=k.shape[0]; X,Y=x-m//2,y-m//2
            if X<0 or Y<0 or X+m>W or Y+m>H: continue
            im[Y:Y+m,X:X+m]+=k[...,None]*(a*d*math.sin(2*math.pi*n*t+p))*c*.7
        if lad:
            im+=LL*(.86+.10*math.sin(2*math.pi*2*t)+.04*math.sin(2*math.pi*5*t+1))
            for u0,dr,sd,rr,a in parts:
                u=(u0+dr*t)%1; x,y=P(u,sd*.8); rr2=rr*(1.15-.7*u); k=spr(rr2,.9); m=k.shape[0]; X,Y=int(x)-m//2,int(y)-m//2
                if X<0 or Y<0 or X+m>W or Y+m>H: continue
                fx,fy=x-int(x),y-int(y); k=cv2.warpAffine(k.astype(np.float32),np.float32([[1,0,fx],[0,1,fy]]),(m,m))
                im[Y:Y+m,X:X+m]+=k[...,None]*(a*lad*math.sin(math.pi*u)**.6*210)*np.array([1,.9,.7],np.float32)
        for i,(c,a) in enumerate(lays):
            y0=450; im[y0:]=im[y0:]*(1-a[y0:])+c[y0:]
            if i<2:
                yy=600+i*95; mm=0
                for ph in (0,.5):
                    q=(t+ph)%1; w=math.sin(math.pi*q)**2; off=(180 if i else 420)+ (q-.5)*220*(1 if i else -1)
                    mm=mm+w*cv2.warpAffine(M,np.float32([[1,0,-off],[0,1,0]]),(W,420))
                h=min(420,H-yy); mm=(mm[:h]*s['mist']*1.6)[...,None]; im[yy:yy+h]=im[yy:yy+h]*(1-mm)+mc*mm
            if i==1:
                for x,y,w,n,p in dash:
                    v=max(0,math.sin(2*math.pi*n*t+p)); q=np.hanning(w)[None,:,None].astype(np.float32); im[y:y+2,x:x+w]+=q*v*.32*mc*(1-(y-815)/420)
        for x,y,big,core,q in lueurs:                 # flammes : vacillement périodique
            v=.8+.1*math.sin(2*math.pi*31*t)+.07*math.sin(2*math.pi*47*t+1)+.05*math.sin(2*math.pi*73*t+2)
            for k,col,g in((big,(120,66,24),1.),(core,(255,196,110),1.5)):
                m=k.shape[0]; X,Y=x-m//2,y-m//2; x0,y1=max(0,X),max(0,Y); x2,y2=min(W,X+m),min(H,Y+m)
                if x2>x0 and y2>y1: im[y1:y2,x0:x2]+=k[y1-Y:y2-Y,x0-X:x2-X,None]*np.array(col,np.float32)*(v*g)
        yield np.clip(im+dith,0,255).astype(np.uint8)
