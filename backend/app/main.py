from contextlib import asynccontextmanager
from datetime import datetime,timezone
from pathlib import Path
from io import BytesIO
from xml.sax.saxutils import escape
import os, re, json, uuid
from fastapi import FastAPI, HTTPException, Depends, UploadFile, File, Form, BackgroundTasks, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, FileResponse
from pydantic import BaseModel, Field
from .db import db,init
from .auth import current_user,hash_password,verify,token
from .processing import process,save_results,uid
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer
from reportlab.lib.styles import getSampleStyleSheet
STORE=Path(os.getenv("STORAGE_DIR","./data/recordings")).resolve()
MAX=int(os.getenv("MAX_UPLOAD_MB","200"))*1024*1024
EXT={".wav",".mp3",".m4a",".mp4",".ogg",".webm",".flac",".aac"}
def now():return datetime.now(timezone.utc).isoformat()
@asynccontextmanager
async def lifespan(app):
    STORE.mkdir(parents=True,exist_ok=True);init();yield
app=FastAPI(title="AI Meeting Intelligence",lifespan=lifespan)
app.add_middleware(CORSMiddleware,allow_origins=[os.getenv("FRONTEND_ORIGIN","http://localhost:5173")],allow_methods=["*"],allow_headers=["*"])
class Register(BaseModel):
    name:str=Field(min_length=2,max_length=100)
    email:str=Field(max_length=254)
    password:str=Field(min_length=8,max_length=128)
class Login(BaseModel):
    email:str
    password:str=Field(max_length=128)
class Profile(BaseModel):
    name:str=Field(min_length=2,max_length=100)
@app.get("/api/health")
def health():return {"status":"ok"}
@app.post("/api/auth/register",status_code=201)
def register(data:Register):
    email=data.email.strip().lower();name=data.name.strip()
    if not name or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+",email):raise HTTPException(400,"Enter a valid name and email.")
    id=uid()
    try:
        with db() as s:s.run("INSERT INTO users VALUES (?,?,?,?,?)",(id,name,email,hash_password(data.password),now()))
    except Exception as e:
        if "unique" in str(e).lower():raise HTTPException(409,"Email already registered.")
        raise
    return {"access_token":token(id),"token_type":"bearer"}
@app.post("/api/auth/login")
def login(data:Login):
    with db() as s:u=s.one("SELECT * FROM users WHERE email=?",(data.email.strip().lower(),))
    if not u or not verify(data.password,u["password_hash"]):raise HTTPException(401,"Invalid email or password.")
    return {"access_token":token(u["id"]),"token_type":"bearer"}
@app.get("/api/me")
def me(user=Depends(current_user)):return user
@app.patch("/api/me")
def profile(data:Profile,user=Depends(current_user)):
    name=data.name.strip()
    if len(name)<2:raise HTTPException(400,"Enter a valid name.")
    with db() as s:s.run("UPDATE users SET name=? WHERE id=?",(name,user["id"]))
    return {**user,"name":name}
def owned(s,mid,user):
    m=s.one("SELECT * FROM meetings WHERE id=? AND user_id=?",(mid,user["id"]))
    if not m:raise HTTPException(404,"Meeting not found.")
    return m
@app.get("/api/meetings")
def meetings(user=Depends(current_user),q:str="",date_from:str="",date_to:str=""):
    clauses=["m.user_id=?"];args=[user["id"]]
    if q.strip():
        clauses.append("(LOWER(m.title) LIKE ? OR LOWER(COALESCE(t.full_text,'')) LIKE ?)");args.extend(["%"+q.lower()+"%"]*2)
    if date_from:clauses.append("SUBSTR(m.created_at,1,10)>=?");args.append(date_from)
    if date_to:clauses.append("SUBSTR(m.created_at,1,10)<=?");args.append(date_to)
    with db() as s:return s.all("SELECT m.*,r.filename FROM meetings m LEFT JOIN transcripts t ON m.id=t.meeting_id LEFT JOIN recordings r ON m.id=r.meeting_id WHERE "+" AND ".join(clauses)+" ORDER BY m.created_at DESC",args)
@app.post("/api/meetings/upload",status_code=202)
async def upload(tasks:BackgroundTasks,title:str=Form(...),file:UploadFile=File(...),user=Depends(current_user)):
    title=title.strip()
    if not title or len(title)>160:raise HTTPException(400,"Enter a meeting title (1–160 characters).")
    ext=Path(file.filename or "").suffix.lower()
    if ext not in EXT:raise HTTPException(400,"Unsupported file type.")
    mid=uid();path=STORE/(mid+ext);size=0
    try:
        with path.open("wb") as out:
            while chunk:=await file.read(1024*1024):
                size+=len(chunk)
                if size>MAX:raise HTTPException(413,"Recording is too large.")
                out.write(chunk)
        if not size:raise HTTPException(400,"Recording is empty.")
        with db() as s:
            s.run("INSERT INTO meetings VALUES (?,?,?,?,?,?,?,?)",(mid,user["id"],title,now(),"queued",None,None,"audio"))
            s.run("INSERT INTO recordings VALUES (?,?,?)",(mid,str(path),Path(file.filename or "recording").name))
    except BaseException:
        path.unlink(missing_ok=True);raise
    finally:await file.close()
    tasks.add_task(process,mid,str(path))
    return {"id":mid,"status":"queued"}
@app.post("/api/meetings/demo",status_code=201)
def demo(user=Depends(current_user)):
    mid=uid()
    lines=[("Speaker 1","Let's review the product launch and the outstanding design work."),
           ("Speaker 2","We agreed to complete the prototype before the customer review."),
           ("Speaker 1","I will prepare the prototype by Friday."),
           ("Speaker 3","I will send the customer feedback by Monday."),
           ("Speaker 2","The main risk is a delay in getting customer approval."),
           ("Speaker 3","Who will arrange the next review?")]
    segments=[{"id":uid(),"speaker":sp,"text":t,"start_time":i*8.0,"end_time":i*8.0+7} for i,(sp,t) in enumerate(lines)]
    with db() as s:s.run("INSERT INTO meetings VALUES (?,?,?,?,?,?,?,?)",(mid,user["id"],"Product launch · sample transcript",now(),"processing",None,None,"sample"))
    save_results(mid,segments,"en",47,"Illustrative sample transcript, not transcribed from audio.")
    return {"id":mid}
@app.get("/api/meetings/{mid}")
def detail(mid:str,user=Depends(current_user)):
    with db() as s:
        m=owned(s,mid,user)
        m["segments"]=s.all("SELECT ts.id,ts.start_time,ts.end_time,ts.text,sp.label AS speaker FROM transcript_segments ts JOIN speakers sp ON sp.id=ts.speaker_id WHERE ts.meeting_id=? ORDER BY ts.ordinal",(mid,))
        summary=s.one("SELECT output FROM summaries WHERE meeting_id=?",(mid,))
        m["intelligence"]=json.loads(summary["output"]) if summary else None
        m["recording"]=s.one("SELECT filename FROM recordings WHERE meeting_id=?",(mid,))
    return m
@app.post("/api/meetings/{mid}/retry",status_code=202)
def retry(mid:str,tasks:BackgroundTasks,user=Depends(current_user)):
    with db() as s:
        m=owned(s,mid,user);r=s.one("SELECT path FROM recordings WHERE meeting_id=?",(mid,))
        if m["status"]!="failed" or not r:raise HTTPException(409,"Only failed audio meetings can be retried.")
        s.run("UPDATE meetings SET status='queued',error=NULL WHERE id=?",(mid,))
    tasks.add_task(process,mid,r["path"])
    return {"status":"queued"}
@app.delete("/api/meetings/{mid}")
def delete(mid:str,user=Depends(current_user)):
    with db() as s:
        m=owned(s,mid,user)
        if m["status"] in ("processing","queued"):raise HTTPException(409,"Wait for processing to finish.")
        r=s.one("SELECT path FROM recordings WHERE meeting_id=?",(mid,))
        s.run("DELETE FROM meetings WHERE id=?",(mid,))
    if r:Path(r["path"]).unlink(missing_ok=True)
    return {"deleted":True}
@app.get("/api/meetings/{mid}/audio")
def audio(mid:str,user=Depends(current_user)):
    with db() as s:owned(s,mid,user);r=s.one("SELECT path,filename FROM recordings WHERE meeting_id=?",(mid,))
    if not r or not Path(r["path"]).exists():raise HTTPException(404,"Recording not found.")
    return FileResponse(r["path"],filename=r["filename"])
@app.get("/api/meetings/{mid}/pdf")
def pdf(mid:str,user=Depends(current_user)):
    m=detail(mid,user)
    if not m["intelligence"]:raise HTTPException(409,"Meeting is not ready.")
    a=m["intelligence"];buf=BytesIO();sty=getSampleStyleSheet()
    paras=[]
    def p(t,style="BodyText"):paras.append(Paragraph(escape(str(t)),sty[style]));paras.append(Spacer(1,7))
    p("Meeting intelligence report","Title");p(m["title"],"Heading1");p(m["created_at"][:10]);p(a["method"])
    if a.get("note"):p(a["note"])
    p("Executive summary","Heading2");p(a["summary"])
    for key,label in [("discussion","Key discussion"),("decisions","Decisions"),("actions","Action items"),("risks","Risks and concerns"),("questions","Open questions"),("topics","Topics")]:
        p(label,"Heading2")
        for row in a[key]:
            line=f'[{int(row["start"]//60):02d}:{int(row["start"]%60):02d}] {row["text"]}'
            if key=="actions":line+=f' | Owner: {row["owner"]} | Deadline: {row["deadline"]}'
            p(line)
        if not a[key]:p("None identified.")
    SimpleDocTemplate(buf,title="Meeting intelligence report").build(paras);buf.seek(0)
    return StreamingResponse(buf,media_type="application/pdf",headers={"Content-Disposition":"attachment; filename=meeting-report.pdf"})
