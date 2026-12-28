"""Independent, deterministic frame effects. No external effect code or artwork."""
from dataclasses import dataclass, field
from functools import lru_cache
from math import sin, cos, pi, exp
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance, ImageOps

BG = "#102231"
ACCENT = "#36D6BE"
WHITE = "#F7F4E8"
REGISTRY = {}

def register(name, category, label, needs=(), **defaults):
    def wrap(fn):
        REGISTRY[name] = dict(id=name, category=category, label=label, needs=list(needs),
                              defaults=defaults, render=fn)
        return fn
    return wrap

def clamp(x): return max(0., min(1., x))
def ease(x): x=clamp(x); return x*x*(3-2*x)
def rgb(color): return tuple(int(color[i:i+2],16) for i in (1,3,5))
def opacity(im, a):
    im=im.convert("RGBA"); im.putalpha(im.getchannel("A").point(lambda x:round(x*clamp(a)))); return im
@lru_cache(maxsize=128)
def font(size, bold=True):
    return ImageFont.truetype("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf", max(8,int(size)))
def label(draw, text, xy, size, maxw, color=WHITE, bold=True, anchor="mm"):
    text=str(text)[:180]; size=max(10,int(size))
    f=font(size,bold)
    while draw.textlength(text,font=f)>maxw and size>8:
        size-=max(1,size//14); f=font(size,bold)
    draw.text(xy,text,font=f,fill=color,anchor=anchor,stroke_width=0)
def panel(w,h, color=BG, radius=None, border=None):
    im=Image.new("RGBA",(max(1,int(w)),max(1,int(h))))
    d=ImageDraw.Draw(im); d.rounded_rectangle((0,0,im.width-1,im.height-1),
        radius=radius if radius is not None else max(3,im.height//10),fill=color,outline=border,width=max(1,im.width//160))
    return im
def cover(im, size): return ImageOps.fit(im.convert("RGB"),tuple(map(int,size)),method=Image.Resampling.LANCZOS)
def rounded_media(im,size):
    w,h=map(int,size); base=cover(im,(w,h)).convert("RGBA")
    m=Image.new("L",(w,h)); ImageDraw.Draw(m).rounded_rectangle((0,0,w-1,h-1),radius=max(3,w//13),fill=255)
    base.putalpha(m); return base

@dataclass
class Frame:
    image: Image.Image
    t: float
    start: float
    end: float
    params: dict
    mask: Image.Image|None=None
    face: tuple|None=None
    assets: list=field(default_factory=list)
    state: dict=field(default_factory=dict)
    audio: list=field(default_factory=list)
    @property
    def w(self): return self.image.width
    @property
    def h(self): return self.image.height
    @property
    def p(self): return clamp((self.t-self.start)/(self.end-self.start))
    @property
    def age(self): return self.t-self.start
    @property
    def a(self): return min(ease(self.age/.24),ease((self.end-self.t)/.20))
    @property
    def text(self): return self.params.get("text","")
    @property
    def color(self): return self.params.get("color",ACCENT)
    @property
    def head(self):
        return (self.face[0], self.face[1]) if self.face else (self.w*.5,self.h*.32)
    def blank(self): return Image.new("RGBA",self.image.size)
    def overlay(self, layer, behind=False, protect=True, strength=None):
        layer=opacity(layer,self.a if strength is None else strength)
        alpha=layer.getchannel("A")
        if behind:
            if self.mask is None: raise ValueError("This effect requires a person mask")
            alpha=Image.fromarray((np.asarray(alpha,dtype=np.float32)*(1-np.asarray(self.mask,dtype=np.float32)/255)).astype("uint8"))
        if protect and self.face:
            x,y,w,h=self.face
            m=Image.new("L",self.image.size,255)
            ImageDraw.Draw(m).ellipse((x-w*.65,y-h*.65,x+w*.65,y+h*.65),fill=0)
            alpha=Image.fromarray((np.asarray(alpha,dtype=np.float32)*np.asarray(m,dtype=np.float32)/255).astype("uint8"))
        layer.putalpha(alpha)
        self.image=Image.alpha_composite(self.image.convert("RGBA"),layer).convert("RGB")
    def put(self,layer,tile,x,y,rotation=0,scale=1):
        if scale<=0:return
        tile=tile.resize((max(1,int(tile.width*scale)),max(1,int(tile.height*scale))),Image.Resampling.BICUBIC)
        if rotation: tile=tile.rotate(rotation,Image.Resampling.BICUBIC,expand=True)
        layer.alpha_composite(tile,(round(x-tile.width/2),round(y-tile.height/2)))
    def mix(self,out,amount=None): self.image=Image.blend(self.image,out.convert("RGB"),clamp(self.a if amount is None else amount))
    def zoom(self,z,x=None,y=None):
        z=max(1.,min(2.5,z)); w,h=self.w,self.h
        x=w/2 if x is None else x;y=h/2 if y is None else y
        l=max(0,min(w-w/z,x-w/(2*z))); top=max(0,min(h-h/z,y-h/(2*z)))
        self.image=self.image.crop((l,top,l+w/z,top+h/z)).resize((w,h),Image.Resampling.BICUBIC)
        if self.face:
            fx,fy,fw,fh=self.face; self.face=((fx-l)*z,(fy-top)*z,fw*z,fh*z)
        if self.mask is not None: self.mask=self.mask.crop((l,top,l+w/z,top+h/z)).resize((w,h),Image.Resampling.BILINEAR)

def text_overlay(f, text, y=.75, size=.075, color=None, bg=None, behind=False):
    out=f.blank(); w,h=f.w,f.h
    if bg:
        tile=panel(w*.88,h*.13,bg,border=f.color)
        label(ImageDraw.Draw(tile),text,(tile.width/2,tile.height/2),w*size,tile.width*.9,color or WHITE)
        f.put(out,tile,w*.5,h*y)
    else:
        label(ImageDraw.Draw(out),text,(w/2,h*y),w*size,w*.92,color or f.color)
    f.overlay(out,behind=behind)

def grade(f, kind):
    a=np.asarray(f.image,dtype=np.float32)/255
    if kind=="amber": a=np.clip(a*[1.10,1.01,.83]+.015,0,1)
    elif kind=="ocean": a=np.clip(a*[.88,1.02,1.15]+.015,0,1)
    elif kind=="silver":
        gray=a@np.array([.2126,.7152,.0722]); a=np.repeat(gray[:,:,None],3,axis=2)
    elif kind=="crush": a=np.clip((a-.5)*1.34+.47,0,1)
    elif kind=="pastel": a=np.clip(a*.79+.17,0,1)
    elif kind=="teal-orange":
        light=a.mean(2,keepdims=True); a=np.clip(a+((light>.52)*np.array([.15,.04,-.05])+(light<=.52)*np.array([-.08,.06,.1])),0,1)
    elif kind=="pop": return ImageEnhance.Color(ImageEnhance.Contrast(f.image).enhance(1.16)).enhance(1.5)
    return Image.fromarray(np.rint(a*255).astype("uint8"))

def make_grade(name,kind,labelstr):
    @register(name,"color",labelstr)
    def apply(f): f.mix(grade(f,kind))
for args in [("warm-grade","amber","Ambre"),("cool-grade","ocean","Océan"),("mono-grade","silver","Noir et blanc"),
             ("contrast-grade","crush","Contraste dense"),("pastel-grade","pastel","Pastel doux"),
             ("teal-orange","teal-orange","Cyan et orange"),("vivid-grade","pop","Couleurs intenses")]: make_grade(*args)

@register("grade-wipe","color","Comparaison avant/après")
def grade_wipe(f):
    right=grade(f,"amber"); x=int(f.w*ease(f.p)); im=f.image.copy()
    im.paste(right.crop((0,0,x,f.h)),(0,0)); ImageDraw.Draw(im).line((x,0,x,f.h),fill=WHITE,width=max(2,f.w//180));f.image=im

@register("edge-shade","color","Vignette",intensity=.48)
def vignette(f):
    yy,xx=np.ogrid[-1:1:complex(f.h),-1:1:complex(f.w)]
    m=1-np.minimum(1,(xx*xx+yy*yy)*.62)*f.params["intensity"]
    f.mix(Image.fromarray(np.asarray(np.asarray(f.image)*m[:,:,None],dtype="uint8")))

@register("film-grain","color","Grain cinéma",intensity=.15)
def grain(f):
    n=np.random.default_rng(round(f.t*1000)).normal(0,18*f.params["intensity"],(f.h,f.w,1))
    f.mix(Image.fromarray(np.clip(np.asarray(f.image,dtype=float)+n,0,255).astype("uint8")))

@register("quick-punch","camera","Zoom d'accent",zoom=1.42)
def punch(f): f.zoom(1+(f.params["zoom"]-1)*sin(pi*f.p)**.65,*f.head)
@register("slow-push","camera","Approche cinéma",zoom=1.45)
def push(f): f.zoom(1+(f.params["zoom"]-1)*ease(f.p),*f.head)
@register("pull-back","camera","Recul progressif",zoom=1.45)
def pull(f): f.zoom(1+(f.params["zoom"]-1)*(1-ease(f.p)))
@register("face-focus","camera","Cadrage visage",needs=("face",),zoom=1.3)
def focus(f):
    f.zoom(1+(f.params["zoom"]-1)*f.a,*f.head)
    x,y,fw,fh=f.face; out=f.blank();d=ImageDraw.Draw(out)
    r=(x-fw*.7,y-fh*.66,x+fw*.7,y+fh*.66)
    for i in [0,1]:
        for j in [0,1]:
            xx=r[i*2];yy=r[1+j*2];dx=(1-2*i)*fw*.24;dy=(1-2*j)*fh*.24
            d.line((xx+dx,yy,xx,yy,xx,yy+dy),fill=f.color,width=max(2,f.w//140))
    f.overlay(out,protect=False)
@register("camera-drift","camera","Dérive latérale",zoom=1.2)
def drift(f): f.zoom(f.params["zoom"],f.w*(.35+.30*ease(f.p)),f.h*.5)
@register("camera-shake","camera","Secousse contrôlée",intensity=.3)
def shake(f): f.zoom(1.09, f.w*(.5+.04*sin(f.age*46)*f.params["intensity"]*f.a),f.h*(.5+.03*cos(f.age*39)*f.a))
@register("soft-focus","camera","Flou de fond",needs=("mask",),intensity=.65)
def softfocus(f):
    blur=f.image.filter(ImageFilter.GaussianBlur(max(2,f.w*.035*f.params["intensity"])))
    f.mix(Image.composite(f.image,blur,f.mask))
@register("subject-light","camera","Lumière sur le sujet",needs=("mask",),intensity=.7)
def subject_light(f):
    dark=ImageEnhance.Brightness(f.image).enhance(1-f.params["intensity"])
    f.mix(Image.composite(f.image,dark,f.mask))
@register("corner-focus","camera","Alternance de cadrage",zoom=1.18)
def corner(f): f.zoom(1+(f.params["zoom"]-1)*f.a,f.w*(.5-.22*sin(2*pi*f.p)),f.h*.38)

@register("rear-title","depth","Titre en arrière-plan",needs=("mask",),text="NOUVEAU",color="#F7F4E8")
def rear_title(f): text_overlay(f,f.text,.35+.05*(1-ease(f.p)),.20,behind=True)
@register("neon-sign","depth","Enseigne lumineuse",needs=("mask",),text="VOTRE MARQUE",color="#77F5D1")
def neon_sign(f):
    layer=f.blank();d=ImageDraw.Draw(layer); label(d,f.text[:max(1,round(len(f.text)*min(1,f.p*2)))],(f.w*.5,f.h*.3),f.w*.18,f.w*.94,f.color)
    glow=layer.filter(ImageFilter.GaussianBlur(max(3,f.w//40)));f.overlay(glow,behind=True);f.overlay(layer,behind=True)
@register("background-solid","depth","Fond coloré",needs=("mask",),color="#28485C")
def solid_bg(f): f.mix(Image.composite(f.image,Image.new("RGB",f.image.size,f.color),f.mask))
@register("background-image","depth","Fond image",needs=("mask","assets"))
def image_bg(f): f.mix(Image.composite(f.image,cover(f.assets[0],f.image.size),f.mask))
@register("subject-outline","depth","Contour du sujet",needs=("mask",),color="#36D6BE")
def outline(f):
    radius=max(3,min(41,(f.w//70)*2+1)); radius+=1-radius%2
    outer=f.mask.filter(ImageFilter.MaxFilter(radius))
    a=np.maximum(0,np.asarray(outer,dtype=int)-np.asarray(f.mask,dtype=int)).astype("uint8")
    layer=Image.new("RGBA",f.image.size,f.color); layer.putalpha(Image.fromarray(a));f.overlay(layer,protect=False)
@register("radial-rays","depth","Rayons derrière le sujet",needs=("mask",),color="#F5BA69")
def rays(f):
    q=f.blank(); d=ImageDraw.Draw(q);x,y=f.head;r=max(f.w,f.h)*1.4
    for i in range(18):
        s=i*2*pi/18+f.p*.18
        d.polygon([(x,y),(x+r*cos(s),y+r*sin(s)),(x+r*cos(s+.075),y+r*sin(s+.075))],fill=(*rgb(f.color),120))
    f.overlay(q,behind=True)

@register("kinetic-title","text","Titre cinétique",text="DÉCOUVREZ")
def kinetic(f): text_overlay(f,f.text,.78-.07*sin(pi*f.p),.105,bg=BG)
@register("lower-third","text","Cartouche de présentation",text="VOTRE NOM",subtitle="Présentation")
def lower(f):
    q=f.blank(); box=panel(f.w*.84,f.h*.145,BG,border=f.color); d=ImageDraw.Draw(box)
    d.rectangle((0,0,max(3,box.width//35),box.height),fill=f.color)
    label(d,f.text,(box.width*.07,box.height*.34),f.w*.061,box.width*.85,anchor="lm")
    label(d,f.params["subtitle"],(box.width*.07,box.height*.72),f.w*.038,box.width*.85,color=f.color,anchor="lm")
    f.put(q,box,f.w*.5-(1-ease(f.age/.32))*f.w,f.h*.81);f.overlay(q)
@register("headline-banner","text","Bandeau éditorial",text="À LA UNE")
def banner(f): text_overlay(f,f.text,.16,.085,bg=BG)
@register("typewriter","text","Texte lettre par lettre",text="Votre message")
def typewriter(f): text_overlay(f,f.text[:round(len(f.text)*min(1,f.p*1.3))]+("│" if int(f.age*5)%2==0 else ""),.81,.065,bg=BG)
@register("ink-draw","text","Écriture révélée",text="Une idée",color="#F6CB83")
def ink(f):
    full=f.blank();d=ImageDraw.Draw(full);label(d,f.text,(f.w*.5,f.h*.76),f.w*.12,f.w*.9,f.color,bold=False)
    x=int(f.w*ease(min(1,f.p*1.5))); full.paste((0,0,0,0),(x,0,f.w,f.h)); f.overlay(full)
@register("crossout","text","Texte barré",text="ANCIEN",color="#ED6A5A")
def crossout(f):
    q=f.blank(); d=ImageDraw.Draw(q);label(d,f.text,(f.w*.5,f.h*.77),f.w*.15,f.w*.9,WHITE)
    d.line((f.w*.08,f.h*.77,f.w*(.08+.84*ease(f.p)),f.h*.77),fill=f.color,width=max(3,f.w//65)); f.overlay(q)
@register("impact-seal","text","Tampon dynamique",text="VALIDÉ",color="#F4AC57")
def seal(f):
    q=f.blank();tile=panel(f.w*.63,f.h*.15,"#142B39",border=f.color)
    label(ImageDraw.Draw(tile),f.text,(tile.width*.5,tile.height*.5),f.w*.09,tile.width*.9,f.color)
    f.put(q,tile,f.w*.5,f.h*.72,-10,1+.35*(1-ease(f.age/.22)));f.overlay(q)
@register("text-cutout","text","Texte ajouré",text="FOCUS",color="#F4C581")
def cutout(f):
    q=f.blank(); d=ImageDraw.Draw(q);d.rectangle((0,f.h*.67,f.w,f.h*.87),fill=f.color)
    label(d,f.text,(f.w*.5,f.h*.77),f.w*.18,f.w*.95,color=(0,0,0,0))
    f.overlay(q)
@register("label-tape","text","Étiquette papier",text="À RETENIR",color="#FFD68B")
def tape(f):
    q=f.blank();d=ImageDraw.Draw(q); y=f.h*.8
    d.polygon([(f.w*.09,y-f.h*.05),(f.w*.9,y-f.h*.06),(f.w*.91,y+f.h*.035),(f.w*.1,y+f.h*.05)],fill=f.color)
    label(d,f.text,(f.w*.5,y),f.w*.07,f.w*.75,BG);f.overlay(q)
@register("title-glow","text","Titre incandescent",text="IMPACT",color="#FFB86B")
def hot_title(f):
    q=f.blank();d=ImageDraw.Draw(q);label(d,f.text,(f.w*.5,f.h*.77),f.w*.17,f.w*.92,f.color)
    f.overlay(q.filter(ImageFilter.GaussianBlur(8)));f.overlay(q)

def card_text(f, title, value, y=.77, x=.5, width=.79):
    box=panel(f.w*width,f.h*.18,(16,34,49,228),border=f.color);d=ImageDraw.Draw(box)
    label(d,title,(box.width*.08,box.height*.23),f.w*.04,box.width*.84,color=f.color,anchor="lm")
    label(d,value,(box.width*.08,box.height*.65),f.w*.09,box.width*.84,anchor="lm")
    q=f.blank();f.put(q,box,x*f.w,y*f.h);f.overlay(q)

@register("glass-stat","graphics","Carte métrique",text="OBJECTIF",value="100")
def stat(f): card_text(f,f.text,f.params["value"])
@register("number-rise","graphics","Compteur progressif",text="CLIENTS",value=100)
def number_rise(f): card_text(f,f.text,f"{round(f.params['value']*ease(f.p)):,}".replace(","," "))
@register("line-chart","graphics","Courbe animée",text="ÉVOLUTION",values=[2,3,2.7,5,4.4,7])
def linechart(f):
    box=panel(f.w*.84,f.h*.22,BG,border=f.color);d=ImageDraw.Draw(box); w,h=box.size
    v=f.params["values"];mn=min(v);mx=max(v);pts=[(w*(.09+.82*i/(len(v)-1)),h*(.85-.54*(s-mn)/max(.01,mx-mn))) for i,s in enumerate(v)]
    for y in [.4,.65,.85]:d.line((w*.08,h*y,w*.92,h*y),fill="#344D5A")
    lim=max(2,min(len(v),1+int(ease(f.p)*(len(v)-1))))
    d.line(pts[:lim],fill=f.color,width=max(2,w//90));x,y=pts[lim-1];r=w*.015;d.ellipse((x-r,y-r,x+r,y+r),fill=WHITE)
    label(d,f.text,(w*.09,h*.13),f.w*.045,w*.8,anchor="lm")
    q=f.blank();f.put(q,box,f.w*.5,f.h*.79);f.overlay(q)
@register("bar-chart","graphics","Histogramme animé",text="RÉSULTATS",values=[4,7,5,9])
def bars(f):
    box=panel(f.w*.84,f.h*.22,BG,border=f.color);d=ImageDraw.Draw(box);w,h=box.size
    vals=f.params["values"];gap=w*.84/len(vals)
    for i,val in enumerate(vals):
        x=w*.08+gap*i+gap*.16; height=h*.56*max(0,val)/max(1,max(vals))*ease(f.p)
        d.rounded_rectangle((x,h*.88-height,x+gap*.65,h*.88),radius=2,fill=f.color)
    label(d,f.text,(w*.08,h*.14),f.w*.045,w*.84,anchor="lm");q=f.blank();f.put(q,box,f.w*.5,f.h*.79);f.overlay(q)
@register("ring-progress","graphics","Anneau de progression",text="PROGRESSION",value=75)
def ring(f):
    box=panel(f.w*.74,f.h*.2,BG,border=f.color);d=ImageDraw.Draw(box);w,h=box.size
    r=h*.32;x=w*.23;y=h*.5;bounds=(x-r,y-r,x+r,y+r);v=clamp(f.params["value"]/100)*ease(f.p)
    d.arc(bounds,0,360,fill="#53616C",width=max(3,int(r*.2)));d.arc(bounds,-90,-90+360*v,fill=f.color,width=max(3,int(r*.2)))
    label(d,f"{round(v*100)}%",(x,y),r*.75,r*1.5)
    label(d,f.text,(w*.46,y),f.w*.05,w*.49,anchor="lm");q=f.blank();f.put(q,box,f.w*.5,f.h*.79);f.overlay(q)
@register("task-board","graphics","Checklist progressive",items=["Découvrir","Choisir","Commander"],text="ÉTAPES")
def tasks(f):
    items=f.params["items"][:5]; box=panel(f.w*.85,f.h*(.11+.053*len(items)),BG,border=f.color);d=ImageDraw.Draw(box);w,h=box.size
    label(d,f.text,(w*.07,h*.11),f.w*.05,w*.86,anchor="lm")
    for i,item in enumerate(items):
        y=h*(.29+.61*(i+.5)/len(items));r=w*.026
        d.rounded_rectangle((w*.07,y-r,w*.07+2*r,y+r),radius=3,outline=f.color,width=2,fill=f.color if f.p>(i+1)/(len(items)+1) else BG)
        if f.p>(i+1)/(len(items)+1):d.line((w*.075,y,w*.088,y+r*.5,w*.11,y-r*.6),fill=BG,width=2)
        label(d,item,(w*.17,y),f.w*.043,w*.77,anchor="lm")
    q=f.blank();f.put(q,box,f.w*.5,f.h*.79);f.overlay(q)
@register("switch-board","graphics","Panneau d'options",items=["Service actif","Suivi","Notifications"])
def switches(f):
    box=panel(f.w*.84,f.h*.26,BG,border=f.color);d=ImageDraw.Draw(box);w,h=box.size
    items=f.params["items"][:5]
    for i,item in enumerate(items):
        y=h*(i+.5)/len(items);on=f.p>(i+1)/(len(items)+1);r=h*.11
        d.rounded_rectangle((w*.72,y-r,w*.92,y+r),radius=int(r),fill=f.color if on else "#53616C")
        x=w*(.87 if on else .77);d.ellipse((x-r*.75,y-r*.75,x+r*.75,y+r*.75),fill=WHITE)
        label(d,item,(w*.07,y),f.w*.038,w*.58,anchor="lm")
    q=f.blank();f.put(q,box,f.w*.5,f.h*.8);f.overlay(q)
@register("rank-board","graphics","Classement",items=["Produit A","Produit B","Produit C"])
def ranking(f):
    box=panel(f.w*.84,f.h*.27,BG,border=f.color);d=ImageDraw.Draw(box);w,h=box.size
    items=f.params["items"][:6]
    for i,item in enumerate(items):
        y=h*(i+.5)/len(items); x=w*.08
        label(d,str(i+1),(x,y),f.w*.045,w*.12,color=f.color)
        label(d,item,(w*.18,y),f.w*.048,w*.74,anchor="lm")
        if i+1<len(items):d.line((w*.06,y+h/(2*len(items)),w*.94,y+h/(2*len(items))),fill="#334D5C")
    q=f.blank();f.put(q,box,f.w*.5,f.h*.79,.0,.85+.15*ease(f.p));f.overlay(q)
@register("receipt-card","graphics","Ticket récapitulatif",items=["Article","Quantité","Total"],text="RÉCAPITULATIF")
def receipt(f):
    tile=panel(f.w*.65,f.h*.31,"#E9E2CF",radius=2);d=ImageDraw.Draw(tile);w,h=tile.size
    label(d,f.text,(w*.5,h*.12),f.w*.044,w*.93,BG)
    for i,s in enumerate(f.params["items"][:6]):
        if f.p>=i/6:
            y=h*(.26+i*.10);label(d,s,(w*.07,y),f.w*.04,w*.85,BG,anchor="lm",bold=False)
            d.line((w*.08,y+h*.07,w*.92,y+h*.07),fill="#AAA28F")
    q=f.blank();f.put(q,tile,f.w*.5,f.h*.75+(1-ease(f.age/.5))*f.h*.35);f.overlay(q)
@register("flip-clock","graphics","Compte à rebours",value=3)
def countdown(f):
    value=max(1,round(f.params["value"])); n=max(1,value-int(f.p*value));card_text(f,"DÉPART",str(n),y=.2,width=.37)
@register("edit-timeline","graphics","Rail de montage",text="MONTAGE")
def timeline(f):
    q=f.blank();box=panel(f.w*.87,f.h*.18,BG,border=f.color);w,h=box.size;d=ImageDraw.Draw(box)
    label(d,f.text,(w*.07,h*.15),f.w*.035,w*.85,anchor="lm")
    for i in range(7):
        d.rounded_rectangle((w*(.07+i*.12),h*.4,w*(.17+i*.12),h*.76),radius=4,fill=["#527B87","#3DB6A2","#B98961"][i%3])
    x=w*(.07+.84*f.p);d.line((x,h*.28,x,h*.91),fill=WHITE,width=3);f.put(q,box,f.w*.5,f.h*.82);f.overlay(q)

@register("message-stack","social","Bulles de messages",items=["Bonjour !","Découvrez notre offre","Contactez-nous"])
def messages(f):
    q=f.blank();items=f.params["items"][:4]
    for i,item in enumerate(items):
        if f.p < i/(len(items)+1):continue
        tile=panel(f.w*.76,f.h*.074,"#EBF3E9");label(ImageDraw.Draw(tile),item,(tile.width*.07,tile.height*.5),f.w*.042,tile.width*.86,BG,anchor="lm")
        f.put(q,tile,f.w*(.47+.06*(i%2)),f.h*(.68+i*.071))
    f.overlay(q)
@register("comment-card","social","Commentaire animé",text="Super idée !",subtitle="COMMENTAIRE")
def comment(f): card_text(f,f.params["subtitle"],f.text[:round(len(f.text)*min(1,f.p*1.5))])
@register("follow-action","social","Bouton d'abonnement",text="SUIVRE")
def follow(f): text_overlay(f,f.text if f.p<.56 else "✓ ABONNÉ",.82,.085,bg="#205C55")
@register("social-frame","social","Encadrement vidéo",text="@votreprofil")
def social_frame(f):
    q=f.blank();d=ImageDraw.Draw(q);w,h=f.w,f.h
    d.rounded_rectangle((w*.035,h*.025,w*.965,h*.965),radius=w*.035,outline=f.color,width=max(3,w//100))
    label(d,f.text,(w*.07,h*.91),w*.047,w*.79,anchor="lm");f.overlay(q)
@register("magazine-cover","social","Couverture éditoriale",text="ÉDITION",subtitle="Le rendez-vous créatif")
def magazine(f):
    q=f.blank();d=ImageDraw.Draw(q);label(d,f.text,(f.w*.5,f.h*.12),f.w*.2,f.w*.93,WHITE)
    label(d,f.params["subtitle"],(f.w*.5,f.h*.91),f.w*.045,f.w*.86,f.color);d.rectangle((f.w*.04,f.h*.03,f.w*.96,f.h*.97),outline=WHITE,width=2);f.overlay(q)
@register("notification","social","Notification générique",text="Nouvelle commande",subtitle="INFORMATION")
def notification(f): card_text(f,f.params["subtitle"],f.text,y=.18)

def media_grid(f, mode, behind=False):
    q=f.blank();front=f.blank();s=min(f.w*.23,f.h*.25);n=min(12,len(f.assets));x,y=f.head
    for i,img in enumerate(f.assets[:n]):
        tile=rounded_media(img,(s,s*1.34))
        ang=2*pi*i/n+2*pi*f.p
        if mode=="orbit": cx=x+f.w*.35*cos(ang);cy=y+f.h*.19*sin(ang);rot=7*sin(ang);scale=.82+.2*sin(ang)
        elif mode=="fan": cx=f.w*(.15+.7*(i+.5)/n);cy=f.h*(.75+.055*abs(i-(n-1)/2));rot=(i-(n-1)/2)*-9;scale=1
        elif mode=="carousel": cx=f.w*.5+f.w*.34*cos(ang);cy=f.h*.75+.045*f.h*sin(ang);rot=0;scale=.65+.35*(1+sin(ang))/2
        elif mode=="wall": cx=f.w*(.18+.32*(i%3));cy=f.h*(.2+.19*(i//3));rot=0;scale=.9
        elif mode=="stack": cx=f.w*(.5+(i-(n-1)/2)*.039);cy=f.h*(.74-i*.014);rot=(i-(n-1)/2)*6;scale=1.25
        elif mode=="lineup": cx=f.w*(.1+.8*(i+.5)/n);cy=f.h*.18;rot=0;scale=min(1,3/n)
        elif mode=="grid": cx=f.w*(.18+.32*(i%3));cy=f.h*(.59+.15*(i//3));rot=0;scale=.64
        elif mode=="logos": cx=f.w*(.5+.34*cos(ang));cy=f.h*(.76+.115*sin(ang));rot=0;scale=.65+.28*cos(ang)
        if mode in ("stack","fan","wall","grid","lineup") and f.p<i/(n+1): continue
        target=front if mode=="orbit" and sin(ang)>0 else q
        f.put(target,tile,cx,cy,rot,scale)
    f.overlay(q,behind=behind)
    if mode=="orbit": f.overlay(front)
def media_fx(name,mode,labelstr,behind=False):
    needs=("assets","mask") if behind else ("assets",)
    @register(name,"media",labelstr,needs=needs)
    def apply(f): media_grid(f,mode,behind)
for a in [("satellite-cards","orbit","Orbite autour du sujet",True),("media-fan","fan","Éventail média"),
          ("media-carousel","carousel","Carrousel perspective"),("media-wall","wall","Mur d'images",True),
          ("card-stack","stack","Pile de cartes"),("media-lineup","lineup","Alignement de visuels"),
          ("gallery-grid","grid","Grille de galerie"),("brand-orbit","logos","Logos tournants")]: media_fx(*a)
@register("split-media","media","Vidéo et démonstration",needs=("assets",),text="")
def split(f):
    base=Image.new("RGB",f.image.size,BG);w,h=f.w,f.h
    base.paste(cover(f.assets[0],(w,int(h*.48))),(0,0))
    base.paste(cover(f.image,(w,h-int(h*.48))),(0,int(h*.48)))
    if f.text: label(ImageDraw.Draw(base),f.text,(w*.5,h*.45),w*.06,w*.9)
    f.mix(base);f.face=None;f.mask=None
@register("picture-in-picture","media","Incrustation média",needs=("assets",))
def pip(f):
    q=f.blank();tile=rounded_media(f.assets[0],(f.w*.43,f.h*.3));f.put(q,tile,f.w*.72,f.h*.75);f.overlay(q)
@register("product-card","media","Fiche produit",needs=("assets",),text="PRODUIT",value="Prix")
def product(f):
    q=f.blank();tile=panel(f.w*.9,f.h*.26,BG,border=f.color);w,h=tile.size;d=ImageDraw.Draw(tile)
    photo=rounded_media(f.assets[0],(w*.39,h*.82));tile.alpha_composite(photo,(int(w*.045),int(h*.09)))
    label(d,f.text,(w*.48,h*.35),f.w*.06,w*.48,anchor="lm")
    label(d,f.params["value"],(w*.48,h*.67),f.w*.08,w*.48,f.color,anchor="lm");f.put(q,tile,f.w*.5,f.h*.79);f.overlay(q)
@register("media-matchcut","media","Alternance de visuels",needs=("assets",),text="")
def matchcut(f):
    im=cover(f.assets[min(len(f.assets)-1,int(f.p*len(f.assets)))],f.image.size)
    f.mix(im);text_overlay(f,f.text,.78,.09,bg=BG) if f.text else None

@register("confetti-burst","particles","Confettis",count=80,color="#F3BA67")
def confetti(f):
    q=f.blank();d=ImageDraw.Draw(q);r=random.Random(42);w,h=f.w,f.h
    for i in range(f.params["count"]):
        x=w*(.5+(r.random()-.5)*1.6*f.p);y=h*(.4-r.uniform(.1,.75)*f.p+1.0*f.p*f.p);s=max(2,w*.009)
        d.rectangle((x,y,x+s*1.5,y+s),fill=[f.color,ACCENT,WHITE,"#ED8077"][i%4])
    f.overlay(q)
@register("floating-sparks","particles","Éclats flottants",count=35)
def sparks(f):
    q=f.blank();d=ImageDraw.Draw(q);rng=random.Random(72)
    for i in range(f.params["count"]):
        x=f.w*rng.random();y=f.h*((rng.random()-f.p*.3)%1);r=max(1,f.w*.013*(.3+.7*sin(f.age*3+i)**2))
        d.polygon([(x-r,y),(x,y-r),(x+r,y),(x,y+r)],fill=f.color)
    f.overlay(q)
@register("symbol-rain","particles","Pluie de symboles",items=["+","✓","•","×"],count=24)
def rain(f):
    q=f.blank();d=ImageDraw.Draw(q);rng=random.Random(4)
    for i in range(f.params["count"]):
        x=f.w*rng.random();y=f.h*((rng.random()+f.p*.7)%1)
        label(d,f.params["items"][i%len(f.params["items"])],(x,y),f.w*.055,f.w*.16,f.color)
    f.overlay(q)
@register("dot-mosaic","transition","Révélation mosaïque")
def mosaic(f):
    step=max(3,int(f.w*(.045*(1-f.p)+.006))); small=f.image.resize((max(1,f.w//step),max(1,f.h//step)),Image.Resampling.BOX)
    q=Image.new("RGB",f.image.size,BG);d=ImageDraw.Draw(q)
    for y in range(small.height):
        for x in range(small.width):
            a=x*step;b=y*step;r=step*(.36+.15*f.p)
            d.ellipse((a,b,a+2*r,b+2*r),fill=small.getpixel((x,y)))
    f.mix(q,1-f.p)
@register("tunnel-echo","transition","Écho de profondeur")
def tunnel(f):
    img=f.image.copy()
    for r in [.78,.57,.40,.29]:
        tile=img.resize((max(1,int(f.w*r)),max(1,int(f.h*r))));img.paste(tile,((f.w-tile.width)//2,(f.h-tile.height)//2))
    f.mix(img)
@register("glitch-slices","transition","Glitch horizontal")
def glitch(f):
    q=f.image.copy();rng=random.Random(int(f.age*12));w,h=f.w,f.h
    for i in range(8):
        y=rng.randrange(h);hh=min(h-y,max(2,h//20));cut=f.image.crop((0,y,w,y+hh));q.paste(cut,(rng.randint(-w//12,w//12),y))
    f.mix(q)
@register("flash-dissolve","transition","Flash doux",intensity=.75)
def flash(f): f.mix(Image.new("RGB",f.image.size,WHITE),sin(pi*f.p)**7*f.params["intensity"])
@register("letterbox","transition","Cadrage cinémascope")
def letterbox(f):
    q=f.blank();d=ImageDraw.Draw(q);y=f.h*.1*f.a;d.rectangle((0,0,f.w,y),fill="#071018");d.rectangle((0,f.h-y,f.w,f.h),fill="#071018");f.overlay(q,protect=False)
@register("freeze-note","transition","Arrêt sur image annoté",text="REGARDEZ")
def freeze(f):
    if "still" not in f.state:f.state["still"]=f.image.copy()
    f.image=f.state["still"].copy();text_overlay(f,f.text,.78,.09,bg=BG)
@register("sketch-arrow","graphics","Flèche dessinée",text="ICI")
def arrow(f):
    q=f.blank();d=ImageDraw.Draw(q);w,h=f.w,f.h;p=ease(f.p);x=w*(.17+.39*p); y=h*(.82-.20*p)
    d.line((w*.17,h*.82,x,y),fill=f.color,width=max(3,w//100));d.polygon([(x,y),(x-w*.06,y+h*.01),(x-w*.01,y+h*.05)],fill=f.color)
    label(d,f.text,(w*.2,h*.88),w*.055,w*.35,f.color);f.overlay(q)
@register("selection-box","graphics","Encadré de sélection",text="2×")
def selection(f):
    q=f.blank();d=ImageDraw.Draw(q);w,h=f.w,f.h;z=.63+.37*ease(f.p);x=w*.5;y=h*.77;rw=w*.3*z;rh=h*.075*z
    d.rectangle((x-rw,y-rh,x+rw,y+rh),outline=f.color,width=3)
    for xx in (x-rw,x+rw):
        for yy in (y-rh,y+rh):d.rectangle((xx-4,yy-4,xx+4,yy+4),fill=f.color)
    label(d,f.text,(x,y),w*.14*z,rw*1.8);f.overlay(q)
@register("waveform","graphics","Visualisation audio",needs=("audio",))
def waveform(f):
    q=f.blank();w,h=f.w,f.h;tile=panel(w*.86,h*.15,BG,border=f.color);d=ImageDraw.Draw(tile);tw,th=tile.size
    samples=f.audio;total=len(samples);center=max(0,min(total-1,int(f.t*100))); seg=[samples[max(0,min(total-1,center-50+i))] for i in range(100)]
    for i,a in enumerate(seg):
        x=tw*(.06+.88*i/100);dy=max(1,th*.38*min(1,a*3));d.line((x,th*.5-dy,x,th*.5+dy),fill=f.color,width=max(1,tw//150))
    f.put(q,tile,w*.5,h*.82);f.overlay(q)
@register("speed-indicator","graphics","Courbe d'accélération visuelle")
def speed_indicator(f):
    f.zoom(1+.25*sin(pi*f.p)**2)
    card_text(f,"MOUVEMENT VISUEL",f"{1+3*sin(pi*f.p)**2:.1f}×",.18,.5,.55)

@register("frosted-dashboard","graphics","Tableau de bord translucide",text="PERFORMANCE",value=75,values=[2,4,3,6,9])
def frosted_dashboard(f):
    q=f.blank();w,h=f.w,f.h; bw,bh=int(w*.89),int(h*.23);x,y=int((w-bw)/2),int(h*.66)
    bg=f.image.crop((x,y,x+bw,y+bh)).filter(ImageFilter.GaussianBlur(max(3,w//27))).convert("RGBA")
    tint=Image.new("RGBA",bg.size,(15,40,50,155));tile=Image.alpha_composite(bg,tint)
    mask=Image.new("L",bg.size); ImageDraw.Draw(mask).rounded_rectangle((0,0,bw-1,bh-1),radius=max(4,bw//18),fill=245);tile.putalpha(mask)
    d=ImageDraw.Draw(tile);d.rounded_rectangle((0,0,bw-1,bh-1),radius=max(4,bw//18),outline=(245,255,255,150),width=max(1,w//200))
    label(d,f.text,(bw*.06,bh*.14),w*.047,bw*.82,anchor="lm");label(d,f"{round(f.params['value']*ease(f.p))}%",(bw*.065,bh*.59),w*.15,bw*.43,anchor="lm")
    vals=f.params["values"];m=min(vals);span=max(vals)-m or 1;pts=[(bw*(.52+.40*i/(len(vals)-1)),bh*(.85-.53*(v-m)/span)) for i,v in enumerate(vals)]
    d.line(pts[:max(2,round(len(pts)*ease(f.p)))],fill=f.color,width=max(2,w//110));f.put(q,tile,w*.5,y+bh/2);f.overlay(q)

@register("promo-price","graphics","Prix promotionnel",text="OFFRE",value="20 000 Ar",subtitle="Disponible maintenant")
def promo_price(f):
    q=f.blank();tile=panel(f.w*.86,f.h*.24,"#E9E4D4");w,h=tile.size;d=ImageDraw.Draw(tile)
    label(d,f.text,(w*.07,h*.16),f.w*.047,w*.85,BG,anchor="lm")
    label(d,f.params["value"],(w*.07,h*.52),f.w*.12,w*.85,"#19665D",anchor="lm")
    label(d,f.params["subtitle"],(w*.07,h*.85),f.w*.037,w*.85,BG,anchor="lm")
    f.put(q,tile,f.w*.5,f.h*.78,scale=.90+.10*ease(f.age/.3));f.overlay(q)

@register("headline-split","graphics","Titre et vidéo en deux zones",text="À DÉCOUVRIR",subtitle="Votre message",color="#E6C28D")
def headline_split(f):
    w,h=f.w,f.h;top=round(h*.34);out=Image.new("RGB",f.image.size,BG)
    d=ImageDraw.Draw(out);d.rectangle((0,0,w,top),fill=f.color)
    label(d,f.text,(w*.5,top*.37),w*.12,w*.88,BG)
    label(d,f.params["subtitle"],(w*.5,top*.76),w*.047,w*.86,BG)
    out.paste(cover(f.image,(w,h-top)),(0,top));f.mix(out);f.mask=None;f.face=None

@register("technical-grid","depth","Grille technique en arrière-plan",needs=("mask",),color="#9FE4D3")
def technical_grid(f):
    q=f.blank();d=ImageDraw.Draw(q);step=max(12,f.w//12);offset=round(f.p*step)
    for x in range(-step,f.w+step,step):d.line((x+offset,0,x+offset,f.h),fill=(*rgb(f.color),100))
    for y in range(-step,f.h+step,step):d.line((0,y+offset,f.w,y+offset),fill=(*rgb(f.color),100))
    f.overlay(q,behind=True)

@register("duotone-poster","depth","Affiche bichrome",needs=("mask",),text="CRÉATION",color="#EAA65D")
def duotone_poster(f):
    gray=ImageOps.grayscale(f.image);colored=ImageOps.colorize(gray,"#122F40","#F5DFC4")
    f.mix(colored);text_overlay(f,f.text,.35,.23,behind=True)
    text_overlay(f,"STUDIO",.84,.07,bg=BG)

@register("headline-stack","graphics","Cartes de titres",items=["Une idée","Un projet","Un résultat"])
def headline_stack(f):
    q=f.blank();items=f.params["items"][:4]
    for i,s in enumerate(items):
        if f.p<(i+1)/(len(items)+2):continue
        tile=panel(f.w*.79,f.h*.095,"#F6E8D7");d=ImageDraw.Draw(tile)
        d.rectangle((0,0,tile.width*.045,tile.height),fill=f.color);label(d,s,(tile.width*.075,tile.height*.5),f.w*.048,tile.width*.88,BG,anchor="lm")
        f.put(q,tile,f.w*.50,f.h*(.59+.10*i),rotation=(-1)**i*2)
    f.overlay(q)

@register("radial-meter","graphics","Cadran de mesure",text="SCORE",value=75)
def radial_meter(f):
    q=f.blank();d=ImageDraw.Draw(q);w,h=f.w,f.h;r=min(w,h)*.16;x=w*.5;y=h*.8
    for i in range(41):
        a=pi+pi*i/40;linecolor=f.color if i<=40*clamp(f.params["value"]/100)*ease(f.p) else "#6D7B7C"
        d.line((x+r*cos(a),y+r*sin(a),x+(r*1.14)*cos(a),y+(r*1.14)*sin(a)),fill=linecolor,width=max(2,w//160))
    a=pi+pi*clamp(f.params["value"]/100)*ease(f.p)
    d.line((x,y,x+r*.8*cos(a),y+r*.8*sin(a)),fill=WHITE,width=max(2,w//100));label(d,f.text,(x,y+r*.38),w*.049,w*.6)
    f.overlay(q)

@register("pixel-sort","transition","Bandes de pixels")
def pixelsort(f):
    a=np.asarray(f.image).copy(); step=max(4,f.h//24)
    for y in range(0,f.h,step):
        if (y//step)%3==0:
            k=np.argsort(a[y:y+step].mean((0,2)))[::-1];a[y:y+step]=a[y:y+step][:,k]
    f.mix(Image.fromarray(a),sin(pi*f.p)*.8)

@register("scanline","color","Balayage lumineux",color="#8DEDD6")
def scanline(f):
    q=f.blank();d=ImageDraw.Draw(q);w,h=f.w,f.h;y=h*f.p;th=max(2,h//90)
    d.rectangle((0,y-th,w,y+th),fill=(*rgb(f.color),170))
    for yy in range(0,h,max(4,h//100)):
        d.line((0,yy,w,yy),fill=(8,25,38,30))
    f.overlay(q,protect=False)

@register("split-comparison","media","Comparaison de deux visuels",needs=("assets",),text="COMPARATIF")
def split_comparison(f):
    w,h=f.w,f.h;top=round(h*.34);out=f.image.copy();im=cover(f.assets[0],(w,top))
    out.paste(im,(0,0));d=ImageDraw.Draw(out);d.line((0,top,w,top),fill=f.color,width=max(2,w//100))
    label(d,f.text,(w*.5,top*.85),w*.065,w*.9,WHITE)
    f.mix(out)

@register("caption-burst","text","Sous-titres par groupes de mots",text="Votre phrase",color="#FFE396")
def caption_burst(f):
    q=f.blank();d=ImageDraw.Draw(q);w,h=f.w,f.h
    # Keep captions on screen for the entire supplied cue, without entrance/exit fade.
    words=f.text.split();split=max(1,(len(words)+1)//2) if len(words)>5 else len(words)
    lines=[" ".join(words[:split])," ".join(words[split:])]
    tile=panel(w*.9,h*(.12 if lines[1] else .077),(7,18,25,225))
    td=ImageDraw.Draw(tile)
    label(td,lines[0],(tile.width*.5,tile.height*(.31 if lines[1] else .5)),w*.060,tile.width*.94,f.color)
    if lines[1]:label(td,lines[1],(tile.width*.5,tile.height*.72),w*.060,tile.width*.94,WHITE)
    f.put(q,tile,w*.5,h*.86);f.overlay(q,strength=1)
