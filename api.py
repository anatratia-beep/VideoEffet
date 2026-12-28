"""Authenticated, single-worker prototype API for a private VideoEffet workspace."""
import hmac
import os
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from fastapi import FastAPI, Header, HTTPException, Depends
from pydantic import BaseModel, Field
from engine import render, listing, probe, check_path, MEDIA_EXT, normalize

app=FastAPI(title="VideoEffet API",version="0.2.0")
root=Path(os.environ.get("VIDEOEFFET_MEDIA_ROOT","./media")).resolve()
token=os.environ.get("VIDEOEFFET_TOKEN","")
executor=ThreadPoolExecutor(max_workers=1)
jobs={}
lock=threading.Lock()

def auth(authorization: str=Header(default="")):
    if not token:raise HTTPException(503,"Set VIDEOEFFET_TOKEN before using the API")
    if not hmac.compare_digest(authorization,"Bearer "+token):raise HTTPException(401,"Unauthorized")

class Request(BaseModel):
    source: str=Field(max_length=300)
    plan: dict
    short_side: int=720
    aspect: str="source"
    fps: int=30
    mask_video: str|None=Field(default=None,max_length=300)
    track: bool=False
    preview_time: float|None=None

@app.get("/v1/effects",dependencies=[Depends(auth)])
def catalog():return listing()

@app.post("/v1/validate",dependencies=[Depends(auth)])
def validate(req:Request):
    try:
        src=check_path(root,req.source,MEDIA_EXT);info=probe(src);plan=normalize(req.plan,info["duration"],root)
        return {"valid":True,"effects":len(plan),"duration":info["duration"]}
    except (ValueError,RuntimeError,OSError) as e:raise HTTPException(422,str(e))

@app.post("/v1/jobs",status_code=202,dependencies=[Depends(auth)])
def submit(req:Request):
    validate(req)
    root.mkdir(parents=True,exist_ok=True)
    job=uuid.uuid4().hex
    with lock:
        if sum(v["status"] in ("queued","running") for v in jobs.values())>=3:raise HTTPException(429,"Render queue full")
        for k in list(jobs):
            if len(jobs)<256:break
            if jobs[k]["status"] in ("complete","failed"):del jobs[k]
        jobs[job]={"status":"queued"}
    def task():
        with lock:jobs[job]["status"]="running"
        try:
            output=f"outputs/{job}"+(".png" if req.preview_time is not None else ".mp4")
            r=render(req.source,output,req.plan,root=root,short_side=req.short_side,aspect=req.aspect,fps=req.fps,preview=req.preview_time,
                mask_video=req.mask_video,track=req.track,segment_model=os.environ.get("VIDEOEFFET_SEGMENT_MODEL") if not req.mask_video else None,face_model=os.environ.get("VIDEOEFFET_FACE_MODEL"))
            r["output"]=output
            with lock:jobs[job].update(status="complete",result=r)
        except Exception as e:
            with lock:jobs[job].update(status="failed",error=str(e))
    executor.submit(task)
    return {"id":job,"status":"queued"}

@app.get("/v1/jobs/{job}",dependencies=[Depends(auth)])
def status(job:str):
    with lock:
        if job not in jobs:raise HTTPException(404,"Unknown job")
        return dict(jobs[job])
