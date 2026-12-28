"""Local caption plans and word-trigger helpers; no mandatory AI service."""
import argparse
import json
from pathlib import Path
import re
import unicodedata

def normalized(s):
    return re.sub(r"[^\w]+","",unicodedata.normalize("NFKC",s).casefold())

def transcription(source,model_dir,language=None):
    from faster_whisper import WhisperModel
    if not Path(model_dir).is_dir():raise ValueError("Provide a locally installed Whisper model directory")
    model=WhisperModel(str(model_dir),device="cpu",compute_type="int8",local_files_only=True)
    segments,_=model.transcribe(str(source),language=language,word_timestamps=True,vad_filter=True)
    return [{"text":w.word.strip(),"start":round(w.start,3),"end":round(w.end,3)} for s in segments for w in s.words or [] if w.word.strip()]

def find_phrase(words,phrase):
    query=[normalized(s) for s in phrase.split() if normalized(s)]
    if not query:raise ValueError("Empty phrase")
    clean=[normalized(w["text"]) for w in words]
    return [(words[i]["start"],words[i+len(query)-1]["end"]) for i in range(len(words)-len(query)+1) if clean[i:i+len(query)]==query]

def captions(words,chunk_size=4):
    effects=[]
    for i in range(0,len(words),chunk_size):
        group=words[i:i+chunk_size]
        if group[-1]["end"]<=group[0]["start"]:continue
        effects.append({"type":"caption-burst","start":group[0]["start"],"end":group[-1]["end"],"params":{"text":" ".join(w["text"] for w in group)}})
    return {"effects":effects}

def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest="command",required=True)
    a=sub.add_parser("transcribe");a.add_argument("source");a.add_argument("model_dir");a.add_argument("output");a.add_argument("--language")
    a=sub.add_parser("captions");a.add_argument("words");a.add_argument("output");a.add_argument("--chunk",type=int,default=4)
    a=sub.add_parser("find");a.add_argument("words");a.add_argument("phrase")
    a=p.parse_args()
    if a.command=="transcribe":data=transcription(a.source,a.model_dir,a.language)
    else:
        words=json.loads(Path(a.words).read_text(encoding="utf-8"))
        if a.command=="find":print(json.dumps(find_phrase(words,a.phrase)));return
        if not 1<=a.chunk<=12:raise ValueError("chunk must be 1–12")
        data=captions(words,a.chunk)
    with open(a.output,"x",encoding="utf-8") as f:json.dump(data,f,ensure_ascii=False,indent=2)
if __name__=="__main__":main()
