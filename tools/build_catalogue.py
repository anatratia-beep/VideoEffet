"""Build the original, silent video reference catalogue from VideoEffet's real frame functions.
The studio scene, matte, face rectangle, media illustrations and audio envelope are synthetic
fixtures. This demonstrates rendering, not detection accuracy or photorealistic AI generation.
"""
import sys, json, math, subprocess, os, tempfile
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from effects.library import REGISTRY, Frame
from workflow import captions
from retime import speed_ramp
OUT=ROOT/'docs/catalogue'
W,H,FPS=320,180,15
DURATION=4
FONT='DejaVuSans-Bold.ttf'
def font(n):return ImageFont.truetype(FONT,n)
def line(d,xy,fill,w=1):d.line(xy,fill=fill,width=w,joint='curve')
def scene(t):
    # A consistent illustrated studio with a deliberately textured background and moving presenter.
    a=np.zeros((H,W,3),np.uint8)
    x,y=np.meshgrid(np.arange(W),np.arange(H))
    light=np.exp(-((x-110)**2/14000+(y-30)**2/9000))
    for i,(b,r) in enumerate(zip([22,38,47],[62,53,37])):a[:,:,i]=np.clip(b+r*light,0,255)
    bg=Image.fromarray(a)
    d=ImageDraw.Draw(bg)
    for i in range(8,330,20):line(d,[(i,0),(i,134)],'#354950')
    d.rounded_rectangle((13,14,92,114),7,fill='#182E39',outline='#7B8E88',width=2)
    d.rectangle((19,22,86,105),fill='#294A58')
    d.ellipse((28,32,43,47),fill='#F7BD74')
    d.polygon([(19,96),(44,61),(60,83),(72,66),(86,92),(86,105),(19,105)],fill='#507A78')
    d.rounded_rectangle((226,24,303,70),5,fill='#132832',outline='#506C70')
    d.text((237,34),'STUDIO',font=font(11),fill='#E6C28C')
    d.text((237,49),'CREATIVE',font=font(7),fill='#A9C6C4')
    for yy in [83,123]:d.rectangle((221,yy,308,yy+3),fill='#A5845E')
    for i,c in enumerate(['#E8B879','#88BAC1','#E4DCCC']):
        d.rounded_rectangle((230+i*24,65,246+i*24,82),3,fill=c)
    d.ellipse((263,93,302,120),fill='#293E3D');d.polygon([(270,102),(259,80),(277,90),(284,75),(294,105)],fill='#88A986')
    d.rectangle((0,142,W,H),fill='#795E48')
    for i in range(-20,360,32):line(d,[(i,144),(i-15,H)],'#8D7053')
    # Layer provides an exact alpha matte, not an inferred mask.
    fg=Image.new('RGBA',(W,H));p=ImageDraw.Draw(fg)
    dx=round(5*math.sin(t*1.55)); dy=round(1.2*math.sin(t*2.2));cx=158+dx;cy=56+dy
    def box(a,b,c,e):return (cx+a,cy+b,cx+c,cy+e)
    p.rounded_rectangle(box(-36,34,36,106),18,fill='#C8D4C2')
    p.ellipse(box(-39,35,39,68),fill='#CEDCCB')
    p.polygon([(cx-35,cy+53),(cx-25,cy+41),(cx-5,cy+54),(cx,cy+99),(cx-40,cy+99)],fill='#A9BEB1')
    p.polygon([(cx+35,cy+53),(cx+25,cy+41),(cx+5,cy+54),(cx,cy+99),(cx+40,cy+99)],fill='#A9BEB1')
    p.rounded_rectangle(box(-13,17,13,44),7,fill='#AA684D')
    p.polygon([(cx-13,cy+34),(cx,cy+50),(cx+13,cy+34)],fill='#B7C8BB')
    p.ellipse(box(-28,-33,28,26),fill='#292A32')
    p.ellipse(box(-28,-2,-20,10),fill='#BA7656');p.ellipse(box(20,-2,28,10),fill='#BA7656')
    p.rounded_rectangle(box(-23,-24,23,30),19,fill='#C48662')
    p.ellipse(box(-19,-22,19,20),fill='#D79B74')
    p.polygon([(cx-25,cy-13),(cx-22,cy-30),(cx+7,cy-35),(cx+26,cy-23),(cx+24,cy-6),(cx+12,cy-17),(cx-6,cy-15),(cx-24,cy-6)],fill='#283039')
    p.arc(box(-15,-7,-4,-1),195,350,fill='#6B4740',width=2);p.arc(box(4,-7,15,-1),195,350,fill='#6B4740',width=2)
    blink=abs(math.sin(t*1.4))<.045
    for ex in [-10,10]:p.ellipse(box(ex-2,1,ex+2,2 if blink else 5),fill='#312B31')
    line(p,[(cx,cy+5),(cx-2,cy+12),(cx+2,cy+13)],'#A66A53')
    p.arc(box(-7,12,7,24),10,170,fill='#854B47',width=2)
    # Natural small arm motion, always inside frame.
    angle=round(5*math.sin(t*2.0));p.rounded_rectangle(box(-40,64,-23,100),8,fill='#A9BEB1')
    p.rounded_rectangle(box(23,63+angle,40,98+angle),8,fill='#A9BEB1')
    p.ellipse(box(-27,87,-5,103),fill='#C48662');p.ellipse(box(5,86+angle,27,103+angle),fill='#C48662')
    # Distinct demo product on the table, stays visible during camera moves.
    p.rounded_rectangle((cx-12,137,cx+12,165),4,fill='#E3B674',outline='#F6D69B')
    p.rectangle((cx-8,144,cx+8,155),fill='#213D47')
    p.text((cx,149),'V',anchor='mm',font=font(9),fill='#F8E2B6')
    return Image.alpha_composite(bg.convert('RGBA'),fg).convert('RGB'),fg.getchannel('A'),(cx,cy,46,60)
def media_assets():
    colors=[('#164452','#F6BC78'),('#493F65','#D9C3F1'),('#733D3D','#FFE4AF'),('#355D4B','#C2E5AF')]
    arr=[]
    for n,(bg,accent) in enumerate(colors):
        im=Image.new('RGB',(180,240),bg);d=ImageDraw.Draw(im)
        d.ellipse((16,22,164,170),outline=accent,width=2)
        d.ellipse((40,60,140,160),fill=accent)
        if n%2:d.rounded_rectangle((65,47,115,178),12,fill='#F3E5CC',outline='#473C41',width=2)
        else:d.rounded_rectangle((54,85,126,157),8,fill='#EFE7CE',outline='#473C41',width=2)
        d.text((90,191),['AURA','NOVA','LUMEN','VITA'][n],anchor='mm',font=font(16),fill=accent)
        d.text((90,213),'VISUEL DÉMO',anchor='mm',font=font(8),fill='#E4EADA')
        arr.append(im)
    return arr
ASSETS=media_assets()
LEVELS=[.15+.2*abs(math.sin(i*.14))+.55*abs(math.sin(i*.047))*abs(math.cos(i*.71)) for i in range(700)]
SKILLS={
'product-ad':('Montage publicitaire',[('quick-punch',.25,1.25,{}),('product-card',1.25,3.0,{'text':'AURA','value':'20 000 Ar'}),('promo-price',3,5,{'text':'OFFRE DÉMO'})]),
'talking-head':('Face caméra',[('slow-push',.3,2.4,{}),('lower-third',.5,2,{'text':'PRÉSENTATEUR','subtitle':'Démo studio'}),('quick-punch',2.4,3.3,{}),('message-stack',3.3,5,{})]),
'motion-graphics':('Motion graphics',[('line-chart',.4,2.5,{}),('ring-progress',2.5,5,{})]),
'depth-compositing':('Détourage et profondeur',[('rear-title',.4,2.5,{}),('subject-outline',2.5,5,{})]),
'captions':('Sous-titres synchronisés',[(e['type'],e['start'],e['end'],e['params']) for e in captions([{'text':v,'start':.4+i*.43,'end':.4+(i+1)*.43} for i,v in enumerate('Bonjour voici notre studio découvrez les effets en vidéo'.split())],3)['effects']]),
'retiming':('Accélération progressive',[])
}
def encode(path,frames,fps=FPS):
    cmd=['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(fps),'-i','pipe:0','-an','-c:v','libx264','-threads','1','-preset','fast','-crf','28','-pix_fmt','yuv420p','-movflags','+faststart',str(path)]
    p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        for im in frames:p.stdin.write(im.tobytes())
    finally:p.stdin.close()
    err=p.stderr.read()
    if p.wait():raise RuntimeError(err.decode())
def process(item):
    id,plan,duration=item;state={};dest=OUT/'clips'/f'{id}.mp4';poster=None
    if id=='skill-retiming':
        # Actual retime module, with a moving marker makes the speed change legible.
        with tempfile.TemporaryDirectory() as td:
            td=Path(td)
            def moving():
                for i in range(6*FPS):
                    t=i/FPS;im,_,_=scene(t);d=ImageDraw.Draw(im)
                    d.rounded_rectangle((16,145,304,174),8,fill='#142A35')
                    d.ellipse((20+int(i/(6*FPS-1)*260),151,32+int(i/(6*FPS-1)*260),163),fill='#FFC879')
                    yield im
            encode(td/'source.mp4',moving())
            speed_ramp('source.mp4','ramp.mp4',.5,5.5,peak=2.5,steps=8,root=td)
            subprocess.run(['ffmpeg','-v','error','-y','-i',str(td/'ramp.mp4'),'-an','-r',str(FPS),'-c:v','libx264','-threads','1','-crf','28','-movflags','+faststart',str(dest)],check=True)
    else:
        def frames():
            for i in range(round(duration*FPS)):
                t=i/FPS;im,mask,face=scene(t)
                for j,(key,start,end,params) in enumerate(plan):
                    if not start<=t<end:continue
                    e=REGISTRY[key]
                    f=Frame(im,t,start,end,{**e['defaults'],**params},mask,face,ASSETS,state.setdefault(j,{}),LEVELS)
                    e['render'](f);im=f.image
                yield im
        encode(dest,frames())
    # Representative frame during the effect; all assets remain deliberately silent.
    sample=1.7 if id!='skill-retiming' else 1.0
    raw=subprocess.run(['ffmpeg','-v','error','-ss',str(sample),'-i',str(dest),'-frames:v','1','-f','image2pipe','-vcodec','mjpeg','-q:v','4','pipe:1'],check=True,stdout=subprocess.PIPE).stdout
    import io
    poster=Image.open(io.BytesIO(raw)).convert('RGB');poster.load()
    return id,poster
def main():
    (OUT/'clips').mkdir(parents=True,exist_ok=True)
    items=[(id,[(id,.4,3.9,{})],DURATION) for id in REGISTRY]
    items.extend(('skill-'+id,plan,5) for id,(_,plan) in SKILLS.items())
    with ProcessPoolExecutor(max_workers=min(5,os.cpu_count() or 2)) as pool:
        posters=list(pool.map(process,items))
    cols=8;pw,ph=160,90
    sheet=Image.new('RGB',(cols*pw,math.ceil(len(posters)/cols)*ph),'#162A36')
    positions={}
    for i,(id,im) in enumerate(posters):
        x,y=i%cols,i//cols;sheet.paste(im.resize((pw,ph),Image.Resampling.LANCZOS),(x*pw,y*ph));positions[id]=[x,y]
    sheet.resize((cols*120,math.ceil(len(posters)/cols)*67+math.ceil(len(posters)/cols)//2),Image.Resampling.LANCZOS).save(OUT/'posters.jpg',quality=64,optimize=True)
    (OUT/'poster-positions.json').write_text(json.dumps({'cols':cols,'rows':math.ceil(len(posters)/cols),'positions':positions}))
    print('Rendered',len(posters),'clips')
if __name__=='__main__':main()
