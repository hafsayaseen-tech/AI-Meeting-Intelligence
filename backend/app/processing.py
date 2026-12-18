























import os, json, uuid, threading, subprocess
from .db import db
from .intelligence import extract
LOCK=threading.Lock()
MODEL=None
DIARIZER=None
def uid():return str(uuid.uuid4())
def transcribe(path):
    global MODEL,DIARIZER
    from faster_whisper import WhisperModel
    if MODEL is None:
        device=os.getenv("WHISPER_DEVICE","cpu")
        MODEL=WhisperModel(os.getenv("WHISPER_MODEL","base"),device=device,compute_type="int8" if device=="cpu" else "float16")
    output,info=MODEL.transcribe(path,beam_size=3,vad_filter=True)
    segments=[{"id":uid(),"start_time":float(x.start),"end_time":float(x.end),"text":x.text.strip(),"speaker":"Unknown speaker"} for x in output if x.text.strip()]
    note=""
    token=os.getenv("HF_TOKEN","")
    if token and segments:
        try:
            from pyannote.audio import Pipeline
            if DIARIZER is None:DIARIZER=Pipeline.from_pretrained(os.getenv("DIARIZATION_MODEL","pyannote/speaker-diarization-community-1"),token=token)
            import tempfile
            with tempfile.TemporaryDirectory() as tmp:
                wav=os.path.join(tmp,"diarization.wav")
                subprocess.run(["ffmpeg","-y","-i",path,"-ac","1","-ar","16000",wav],check=True,capture_output=True)
                diar=DIARIZER(wav)
            annotation=getattr(diar,"exclusive_speaker_diarization",getattr(diar,"speaker_diarization",diar))
            turns=list(annotation.itertracks(yield_label=True))
            labels={}
            for seg in segments:
                best=0; winner=None
                for turn,_,label in turns:
                    overlap=max(0,min(seg["end_time"],turn.end)-max(seg["start_time"],turn.start))
                    if overlap>best:best=overlap;winner=label
                if winner is not None:
                    labels.setdefault(winner,"Speaker "+str(len(labels)+1));seg["speaker"]=labels[winner]
        except Exception:note="Speaker diarization failed; speakers shown as unknown."
    elif segments:note="Speaker diarization not configured; speakers shown as unknown."
    return segments,info.language,float(info.duration),note
def save_results(mid,segments,language,duration,note=""):
    result=extract(segments);result["note"]=note
    with db() as s:
        s.run("DELETE FROM transcript_segments WHERE meeting_id=?",(mid,))
        s.run("DELETE FROM speakers WHERE meeting_id=?",(mid,))
        s.run("DELETE FROM transcripts WHERE meeting_id=?",(mid,))
        s.run("DELETE FROM summaries WHERE meeting_id=?",(mid,))
        s.run("INSERT INTO transcripts VALUES (?,?,?)",(mid,language," ".join(x["text"] for x in segments)))
        speakers={}
        for i,x in enumerate(segments):
            label=x["speaker"]
            if label not in speakers:
                speakers[label]=uid();s.run("INSERT INTO speakers VALUES (?,?,?)",(speakers[label],mid,label))
            s.run("INSERT INTO transcript_segments VALUES (?,?,?,?,?,?,?)",(x["id"],mid,speakers[label],x["start_time"],x["end_time"],x["text"],i))
        s.run("INSERT INTO summaries VALUES (?,?)",(mid,json.dumps(result,ensure_ascii=False)))
        s.run("UPDATE meetings SET status='completed',duration=?,error=NULL WHERE id=?",(duration,mid))
def process(mid,path):
    with LOCK:
        with db() as s:
            if not s.one("SELECT id FROM meetings WHERE id=? AND status='queued'",(mid,)):return
            s.run("UPDATE meetings SET status='processing',error=NULL WHERE id=?",(mid,))
        try:
            segments,lang,duration,note=transcribe(path)
            save_results(mid,segments,lang,duration,note)
        except Exception as e:
            message="Audio processing failed. Check audio format, AI dependencies and model access; then retry."
            if isinstance(e,ModuleNotFoundError):message="AI dependencies missing. Install requirements-ai.txt and retry."
            with db() as s:s.run("UPDATE meetings SET status='failed',error=? WHERE id=?",(message,mid))
