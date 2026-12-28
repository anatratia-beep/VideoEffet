"""Actual piecewise speed ramp: video and original audio share the same edit.
Run before applying a visual timeline. Output timestamps change.
"""
import argparse
import math
from pathlib import Path
import subprocess
import tempfile
import os
from engine import probe,check_path,MEDIA_EXT,number

def tempo_chain(speed):
    factors=[]
    while speed>2:
        factors.append(2.);speed/=2
    while speed<.5:
        factors.append(.5);speed/=.5
    factors.append(speed)
    return ",".join(f"atempo={v:.8f}" for v in factors)

def speed_ramp(source,output,start,end,peak=2.,steps=8,root="."):
    root=Path(root).resolve();src=check_path(root,str(source),MEDIA_EXT);dst=(root/output).resolve()
    if not dst.is_relative_to(root) or dst==src or dst.suffix.lower()!=".mp4" or dst.exists():raise ValueError("Invalid or existing output")
    info=probe(src);duration=info["duration"]
    start=number(start,lambda v:0<=v<duration,"start")
    end=number(end,lambda v:start<v<=duration,"end")
    peak=number(peak,lambda v:1<=v<=4,"peak")
    if not isinstance(steps,int) or isinstance(steps,bool) or not 3<=steps<=16:raise ValueError("steps must be 3–16")
    if (end-start)/steps<max(.05,2/info["fps"]):raise ValueError("Ramp window too short for requested steps")
    spans=[]
    if start>0:spans.append((0,start,1.))
    for i in range(steps):
        a=start+(end-start)*i/steps;b=start+(end-start)*(i+1)/steps
        s=1+(peak-1)*math.sin(math.pi*(i+.5)/steps)**2
        spans.append((a,b,s))
    if end<duration:spans.append((end,duration,1.))
    filters=[];links=[]
    for i,(a,b,s) in enumerate(spans):
        filters.append(f"[0:v]trim=start={a}:end={b},setpts=(PTS-STARTPTS)/{s:.8f}[v{i}]")
        links.append(f"[v{i}]")
        if info["audio"]:
            filters.append(f"[0:a:0]atrim=start={a}:end={b},asetpts=PTS-STARTPTS,{tempo_chain(s)}[a{i}]")
            links.append(f"[a{i}]")
    filters.append("".join(links)+f"concat=n={len(spans)}:v=1:a={int(info['audio'])}[outv]"+("[outa]" if info["audio"] else ""))
    dst.parent.mkdir(parents=True,exist_ok=True);fd,tmp=tempfile.mkstemp(suffix=".mp4",dir=dst.parent);os.close(fd)
    try:
        cmd=["ffmpeg","-nostdin","-v","error","-y","-i",str(src),"-filter_complex_threads","1","-filter_complex",";".join(filters),"-map","[outv]"]
        if info["audio"]:cmd+=["-map","[outa]","-c:a","aac"]
        cmd+=["-r","30","-c:v","libx264","-threads","2","-pix_fmt","yuv420p","-movflags","+faststart",tmp]
        subprocess.run(cmd,check=True,timeout=600)
        if dst.exists():raise FileExistsError(str(dst))
        os.replace(tmp,dst)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
    return dst

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source");p.add_argument("output");p.add_argument("--start",type=float,required=True);p.add_argument("--end",type=float,required=True);p.add_argument("--peak",type=float,default=2);p.add_argument("--steps",type=int,default=8);p.add_argument("--root",default=".")
    a=p.parse_args();print(speed_ramp(a.source,a.output,a.start,a.end,a.peak,a.steps,a.root))
