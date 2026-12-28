"""VideoEffet: validated timeline, bounded-memory video renderer."""
import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile
from contextlib import ExitStack
from fractions import Fraction
import numpy as np
from PIL import Image
from effects.library import REGISTRY, Frame

MAX_EFFECTS=128
MAX_SECONDS=600
MAX_PIXELS=8_847_360
MEDIA_EXT={".mp4",".mov",".mkv",".webm",".m4v",".avi"}
IMAGE_EXT={".png",".jpg",".jpeg",".webp"}
ALIASES={
    "lean-in":"quick-punch","locked-on":"face-focus","spotlight":"subject-light",
    "backdrop-word":"rear-title","orbit":"satellite-cards","broll-split":"split-media",
    "moody":"contrast-grade","glass-widgets":"glass-stat","countdown-flip":"flip-clock",
    "logo-pop":"brand-orbit","carousel-spin":"media-carousel","slow-zoom":"slow-push"
}
Image.MAX_IMAGE_PIXELS=MAX_PIXELS*2

def listing():
    return [{k:v for k,v in e.items() if k!="render"} for e in REGISTRY.values()]

def run(cmd):
    return subprocess.run(cmd,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=60).stdout

def probe(path):
    data=json.loads(run(["ffprobe","-v","error","-show_format","-show_streams","-of","json",str(path)]))
    vs=next((s for s in data["streams"] if s["codec_type"]=="video"),None)
    if vs is None:raise ValueError("No video stream")
    duration=float(vs.get("duration") or data["format"].get("duration",0))
    if not math.isfinite(duration) or not 0<duration<=MAX_SECONDS:raise ValueError("Video duration must be 0–600 s")
    fps=float(Fraction(vs.get("avg_frame_rate") or "30/1")) if vs.get("avg_frame_rate")!="0/0" else 30.
    if not math.isfinite(fps) or fps<=0: fps=30.
    w,h=int(vs["width"]),int(vs["height"])
    rotation=next((int(s.get("rotation",0)) for s in vs.get("side_data_list",[]) if "rotation" in s),0)
    if abs(rotation)%180==90:w,h=h,w
    return dict(duration=duration,fps=fps,width=w,height=h,audio=any(s["codec_type"]=="audio" for s in data["streams"]))

def number(v, valid, label):
    if isinstance(v,bool) or not isinstance(v,(float,int)) or not math.isfinite(v) or not valid(v):raise ValueError(f"Invalid {label}: {v!r}")
    return float(v)

def check_path(root,name,extensions):
    if not isinstance(name,str) or not name:raise ValueError("Expected a file path")
    root=Path(root).resolve(); p=(root/name).resolve()
    if not p.is_relative_to(root) or p.suffix.lower() not in extensions or not p.is_file():raise ValueError(f"Invalid or inaccessible media: {name}")
    return p

def normalize(raw,duration,root):
    if not isinstance(raw,dict) or not isinstance(raw.get("effects"),list) or not 1<=len(raw["effects"])<=MAX_EFFECTS:raise ValueError("effects must contain 1–128 items")
    out=[]
    for e in raw["effects"]:
        if not isinstance(e,dict):raise ValueError("Invalid effect object")
        key=e.get("type")
        if not isinstance(key,str):raise ValueError("Invalid effect type")
        key=ALIASES.get(key,key)
        if key not in REGISTRY:raise ValueError(f"Unknown effect: {key}")
        definition=REGISTRY[key]; start=number(e.get("start",0),lambda v:0<=v<duration,"start")
        end=number(e.get("end",duration),lambda v:start<v<=duration+.001,"end")
        p=e.get("params",{})
        if not isinstance(p,dict):raise ValueError("params must be an object")
        defaults=definition["defaults"]; extra=set(p)-set(defaults)-{"assets"}
        if extra:raise ValueError(f"{key}: unknown parameters {sorted(extra)}")
        params={**defaults,**p}
        for k,default in defaults.items():
            v=params[k]
            if isinstance(default,str):
                if not isinstance(v,str) or len(v)>180:raise ValueError(f"Bad {k}")
                if k=="color" and (len(v)!=7 or not v.startswith("#") or any(c not in "0123456789abcdefABCDEF" for c in v[1:])):raise ValueError("Use #RRGGBB")
            elif isinstance(default,list):
                if not isinstance(v,list) or not 1<=len(v)<=24:raise ValueError(f"Invalid list: {k}")
                if k=="values":
                    if len(v)<2:raise ValueError("At least two chart values")
                    for n in v:number(n,lambda x:abs(x)<=1e12,k)
                elif any(not isinstance(s,str) or len(s)>120 for s in v):raise ValueError("Invalid items")
            else:
                hi,lo={"zoom":(2.5,1),"intensity":(1,0),"count":(400,1),"value":(1e9,0)}.get(k,(1e9,0))
                number(v,lambda x:lo<=x<=hi,k)
                if k=="count":
                    if int(v)!=v:raise ValueError("count must be integer")
                    params[k]=int(v)
        assets=params.pop("assets",[])
        if not isinstance(assets,list) or len(assets)>12:raise ValueError("assets must be a list of up to 12 paths")
        if "assets" in definition["needs"] and not assets:raise ValueError(f"{key} needs assets")
        paths=[check_path(root,a,MEDIA_EXT|IMAGE_EXT) for a in assets]
        out.append(dict(type=key,start=start,end=min(end,duration),params=params,assets=paths))
    if sum(len(e["assets"]) for e in out)>48:raise ValueError("At most 48 asset references per plan")
    return out

def dimensions(info,short_side,aspect):
    if short_side not in {180,240,360,480,720,1080,1440,2160}:raise ValueError("Unsupported resolution")
    ratio={"9:16":9/16,"16:9":16/9,"1:1":1}.get(aspect,info["width"]/info["height"])
    w,h=(short_side,short_side/ratio) if ratio<=1 else (short_side*ratio,short_side)
    w,h=round(w/2)*2,round(h/2)*2
    if w*h>MAX_PIXELS:raise ValueError("Resolution too large")
    return w,h

class Decoder:
    def __init__(self,path,w,h,fps,gray=False,offset=0):
        self.w,self.h,self.gray=w,h,gray
        cmd=["ffmpeg","-nostdin","-v","error","-threads","1","-ss",str(offset),"-i",str(path),"-map","0:v:0","-an",
             "-filter_threads","1","-vf",f"fps={fps},scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1",
             "-pix_fmt","gray" if gray else "rgb24","-threads","1","-f","rawvideo","pipe:1"]
        self.proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    def read(self):
        n=self.w*self.h*(1 if self.gray else 3)
        raw=self.proc.stdout.read(n)
        if not raw:
            if self.proc.wait()!=0:raise RuntimeError("Video decode failed")
            return None
        if len(raw)!=n:raise RuntimeError("Truncated video frame")
        return Image.frombytes("L" if self.gray else "RGB",(self.w,self.h),raw)
    def close(self):
        if self.proc.stdout:self.proc.stdout.close()
        if self.proc.poll() is None:self.proc.terminate()
        try:self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:self.proc.kill();self.proc.wait()
    def __enter__(self):return self
    def __exit__(self,*_):self.close()

class Vision:
    """Optional local computer vision. A missing detection is never fabricated."""
    def __init__(self,need_face,segment_model=None,face_model=None):
        self.need_face=need_face;self.face_detector=None;self.segmenter=None;self.previous=None;self.last_t=-1
        if need_face:
            try:import cv2
            except ImportError:raise RuntimeError("Install requirements-vision.txt for face tracking")
            self.cv=cv2
            if face_model:
                self.face_detector=cv2.FaceDetectorYN.create(str(face_model),"",(320,320),.7,.3,50)
            else:
                self.face_detector=cv2.CascadeClassifier(cv2.data.haarcascades+"haarcascade_frontalface_default.xml")
        if segment_model:
            try:
                import mediapipe as mp
                from mediapipe.tasks.python import vision
            except ImportError:raise RuntimeError("Install requirements-vision.txt for person segmentation")
            self.mp=mp
            self.segmenter=vision.ImageSegmenter.create_from_options(vision.ImageSegmenterOptions(
                base_options=mp.tasks.BaseOptions(model_asset_path=str(segment_model)),
                running_mode=vision.RunningMode.VIDEO,output_confidence_masks=True,output_category_mask=False))
    def analyze(self,image,t,do_face=True,do_mask=True):
        w,h=image.size;face=None;mask=None
        if self.face_detector is not None and do_face:
            cv=self.cv;small=image.copy();small.thumbnail((480,480));a=np.asarray(small);sw,sh=small.size
            if hasattr(self.face_detector,"setInputSize"):
                self.face_detector.setInputSize((sw,sh));_,res=self.face_detector.detect(cv.cvtColor(a,cv.COLOR_RGB2BGR))
                boxes=[] if res is None else [tuple(v[:4]) for v in res]
            else: boxes=list(self.face_detector.detectMultiScale(cv.cvtColor(a,cv.COLOR_RGB2GRAY),1.12,5,minSize=(24,24)))
            if len(boxes):
                x,y,bw,bh=max(boxes,key=lambda box:box[2]*box[3])
                new=np.array([(x+bw/2)*w/sw,(y+bh/2)*h/sh,bw*w/sw,bh*h/sh])
                if self.previous is not None and t-self.last_t<.5:new=.38*new+.62*self.previous
                self.previous=new;self.last_t=t;face=tuple(new)
            elif self.previous is not None and t-self.last_t<.18:face=tuple(self.previous)
            else:self.previous=None
        if self.segmenter is not None and do_mask:
            src=image.copy();src.thumbnail((512,512))
            mpimage=self.mp.Image(image_format=self.mp.ImageFormat.SRGB,data=np.ascontiguousarray(src))
            result=self.segmenter.segment_for_video(mpimage,round(t*1000))
            a=np.array(result.confidence_masks[-1].numpy_view(),copy=True).squeeze()
            mask=Image.fromarray(np.clip(a*255,0,255).astype("uint8")).resize((w,h),Image.Resampling.BILINEAR)
        return face,mask
    def close(self):
        if self.segmenter:self.segmenter.close()

def audio_levels(path):
    data=run(["ffmpeg","-nostdin","-v","error","-i",str(path),"-map","0:a:0","-vn","-ac","1","-ar","8000","-f","f32le","pipe:1"])
    a=np.frombuffer(data,dtype="<f4")
    if not a.size:raise ValueError("No audio samples")
    a=np.pad(a,(0,(-len(a))%80)).reshape(-1,80)
    return np.sqrt(np.mean(a*a,axis=1)).tolist()

class MediaAsset:
    def __init__(self,path,fps):
        self.decoder=None;self.frame=None
        if path.suffix.lower() in IMAGE_EXT:
            with Image.open(path) as image:
                image.load(); self.frame=image.convert("RGB")
        else:
            info=probe(path);ratio=info["width"]/info["height"];w,h=(360,360/ratio) if ratio>=1 else (360*ratio,360)
            self.decoder=Decoder(path,max(2,round(w/2)*2),max(2,round(h/2)*2),fps)
    def next(self):
        if self.decoder:
            im=self.decoder.read()
            if im is None:
                self.decoder.close();self.decoder=None
            else:self.frame=im
        if self.frame is None:raise ValueError("Asset has no decodable image")
        return self.frame
    def close(self):
        if self.decoder:self.decoder.close()

def render(source,output,plan,root=".",short_side=720,aspect="source",fps=30,preview=None,mask_video=None,segment_model=None,face_model=None,track=False):
    root=Path(root).resolve();source=check_path(root,str(source),MEDIA_EXT)
    if isinstance(fps,bool) or fps not in (12,15,24,25,30,50,60):raise ValueError("Unsupported FPS")
    if aspect not in ("source","9:16","16:9","1:1"):raise ValueError("Invalid aspect")
    output=(root/output).resolve()
    if not output.is_relative_to(root) or output==source or output.suffix.lower() != (".png" if preview is not None else ".mp4"):raise ValueError("Unsafe output path or wrong extension")
    if output.exists():raise FileExistsError(f"Output already exists: {output}")
    info=probe(source);timeline=normalize(plan,info["duration"],root);w,h=dimensions(info,short_side,aspect)
    if output in [a for e in timeline for a in e["assets"]]:raise ValueError("Output cannot overwrite assets")
    needs=set(n for e in timeline for n in REGISTRY[e["type"]]["needs"])
    if "mask" in needs and not (mask_video or segment_model):raise ValueError("Mask-dependent effects require --mask-video or --segment-model")
    if "audio" in needs and not info["audio"]:raise ValueError("Waveform requires source audio")
    if preview is not None:number(preview,lambda v:0<=v<info["duration"],"preview")
    maskpath=check_path(root,mask_video,MEDIA_EXT) if mask_video else None
    if maskpath and probe(maskpath)["duration"]+1/fps<info["duration"]:raise ValueError("Mask video is shorter than source")
    if segment_model and maskpath:raise ValueError("Choose one segmentation source")
    for v in (segment_model,face_model):
        if v and not Path(v).is_file():raise ValueError("Model file not found")
    vision=Vision(track or "face" in needs,segment_model,face_model)
    levels=audio_levels(source) if "audio" in needs else []
    output.parent.mkdir(parents=True,exist_ok=True)
    tmp=None;enc=None; count=0; skipped=set(); states=[{} for _ in timeline]
    try:
        with ExitStack() as stack:
            stack.callback(vision.close)
            reader=stack.enter_context(Decoder(source,w,h,fps))
            mask_reader=stack.enter_context(Decoder(maskpath,w,h,fps,gray=True)) if maskpath else None
            assets=[]
            assets=[None for _ in timeline]
            fd,tmp=tempfile.mkstemp(suffix=output.suffix,dir=output.parent);os.close(fd)
            if preview is None:
                cmd=["ffmpeg","-nostdin","-v","error","-y","-f","rawvideo","-pixel_format","rgb24","-video_size",f"{w}x{h}","-framerate",str(fps),"-i","pipe:0",
                     "-i",str(source),"-map","0:v:0","-map","1:a:0?","-c:v","libx264","-threads","2","-preset","fast","-crf","19","-pix_fmt","yuv420p","-c:a","aac","-b:a","192k","-t",str(info["duration"]),"-movflags","+faststart",tmp]
                enc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stderr=subprocess.DEVNULL)
            for i in range(math.ceil(info["duration"]*fps)+2):
                image=reader.read()
                if image is None:break
                t=i/fps;mask=mask_reader.read() if mask_reader else None
                if mask_reader and mask is None:raise RuntimeError("Mask ended before source")
                active=[(j,e) for j,e in enumerate(timeline) if e["start"]<=t<e["end"]]
                for j,e in enumerate(timeline):
                    if assets[j] is not None and t>=e["end"]:
                        for a in assets[j]:a.close()
                        assets[j]=None
                if active:
                    active_needs={n for _,e in active for n in REGISTRY[e["type"]]["needs"]}
                    face,auto_mask=vision.analyze(image,t,do_face=track or "face" in active_needs,do_mask="mask" in active_needs)
                    if auto_mask is not None:mask=auto_mask
                    for j,e in active:
                        required=REGISTRY[e["type"]]["needs"]
                        if "face" in required and face is None:skipped.add(e["type"]);continue
                        if "mask" in required and mask is None:
                            skipped.add(e["type"]);continue
                        if assets[j] is None:
                            assets[j]=[]
                            for p in e["assets"]:
                                a=MediaAsset(p,fps);stack.callback(a.close);assets[j].append(a)
                        c=Frame(image,t,e["start"],e["end"],e["params"],mask,face,[a.next() for a in assets[j]],states[j],levels)
                        REGISTRY[e["type"]]["render"](c);image,mask,face=c.image,c.mask,c.face
                if preview is not None:
                    if i>=round(preview*fps):
                        image.save(tmp,format="PNG");count=1;break
                else:
                    enc.stdin.write(image.tobytes());count+=1
            if enc:
                enc.stdin.close()
                if enc.wait()!=0:raise RuntimeError("FFmpeg encode failed")
            if count==0:raise RuntimeError("No output frames")
            if output.exists():raise FileExistsError(str(output))
            os.replace(tmp,output);tmp=None
        return dict(output=str(output),frames=count,width=w,height=h,skipped=sorted(skipped))
    finally:
        if enc and enc.poll() is None:
            if enc.stdin and not enc.stdin.closed:enc.stdin.close()
            enc.terminate();enc.wait()
        if tmp and os.path.exists(tmp):os.unlink(tmp)

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="command",required=True)
    sub.add_parser("list")
    scan=sub.add_parser("probe");scan.add_argument("source")
    for name in ("render","preview"):
        a=sub.add_parser(name);a.add_argument("source");a.add_argument("output");a.add_argument("--plan",required=True)
        a.add_argument("--root",default=".");a.add_argument("--short-side",type=int,default=720);a.add_argument("--aspect",default="source");a.add_argument("--fps",type=int,default=30)
        a.add_argument("--mask-video");a.add_argument("--segment-model");a.add_argument("--face-model");a.add_argument("--track",action="store_true")
        if name=="preview":a.add_argument("--time",type=float,required=True)
    args=p.parse_args()
    if args.command=="list":result=listing()
    elif args.command=="probe":result=probe(args.source)
    else:
        plan=json.loads(Path(args.plan).read_text(encoding="utf-8"))
        result=render(args.source,args.output,plan,root=args.root,short_side=args.short_side,aspect=args.aspect,fps=args.fps,preview=getattr(args,"time",None),mask_video=args.mask_video,segment_model=args.segment_model,face_model=args.face_model,track=args.track)
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=="__main__":main()
