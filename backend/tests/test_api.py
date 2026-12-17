import os,tempfile,unittest
from unittest.mock import patch
from pathlib import Path
tmp=tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"]="sqlite:///"+str(Path(tmp.name)/"test.db")
os.environ["STORAGE_DIR"]=str(Path(tmp.name)/"recordings")
os.environ["JWT_SECRET"]="test-only-long-secret-not-for-production"
os.environ["LLM_API_KEY"]=""
from fastapi.testclient import TestClient
from app.main import app
from app.intelligence import validate
class API(unittest.TestCase):
    def test_end_to_end(self):
        with TestClient(app) as c:
            a=c.post("/api/auth/register",json={"name":"Fahad","email":"fahad@example.com","password":"testpass123"})
            self.assertEqual(a.status_code,201)
            h={"Authorization":"Bearer "+a.json()["access_token"]}
            self.assertEqual(c.get("/api/me",headers=h).json()["name"],"Fahad")
            self.assertEqual(c.post("/api/auth/login",json={"email":"fahad@example.com","password":"wrong"}).status_code,401)
            self.assertEqual(c.post("/api/auth/login",json={"email":"fahad@example.com","password":"testpass123"}).status_code,200)
            self.assertEqual(c.post("/api/auth/register",json={"name":"Fahad","email":"fahad@example.com","password":"testpass123"}).status_code,409)
            d=c.post("/api/meetings/demo",headers=h);self.assertEqual(d.status_code,201)
            id=d.json()["id"]
            m=c.get("/api/meetings/"+id,headers=h).json()
            self.assertEqual(m["status"],"completed");self.assertEqual(len(m["segments"]),6)
            self.assertEqual(len(m["intelligence"]["decisions"]),1)
            self.assertEqual(len(m["intelligence"]["actions"]),2)
            self.assertEqual(len(c.get("/api/meetings?q=prototype",headers=h).json()),1)
            self.assertEqual(c.get("/api/meetings?q=absent",headers=h).json(),[])
            self.assertTrue(c.get("/api/meetings/"+id+"/pdf",headers=h).content.startswith(b"%PDF"))
            b=c.post("/api/auth/register",json={"name":"Other","email":"other@example.com","password":"testpass123"})
            h2={"Authorization":"Bearer "+b.json()["access_token"]}
            self.assertEqual(c.get("/api/meetings/"+id,headers=h2).status_code,404)
            self.assertEqual(c.delete("/api/meetings/"+id,headers=h2).status_code,404)
            self.assertEqual(c.post("/api/meetings/upload",headers=h,data={"title":"bad"},files={"file":("bad.exe",b"x")}).status_code,400)
            self.assertEqual(c.get("/api/meetings",headers=h2).json(),[])
            self.assertEqual(c.delete("/api/meetings/"+id,headers=h).status_code,200)
            self.assertEqual(c.get("/api/meetings/"+id,headers=h).status_code,404)
    def test_upload_pipeline_with_mock_audio_model(self):
        with TestClient(app) as c:
            account=c.post("/api/auth/register",json={"name":"Audio User","email":"audio@example.com","password":"testpass123"})
            h={"Authorization":"Bearer "+account.json()["access_token"]}
            seg={"id":"audio_test_seg","text":"We agreed to review the draft.","speaker":"Speaker 1","start_time":0.0,"end_time":4.0}
            with patch("app.processing.transcribe",return_value=([seg],"en",4.0,"Mock transcription for test")):
                response=c.post("/api/meetings/upload",headers=h,data={"title":"Upload integration test"},files={"file":("test.wav",b"mock bytes","audio/wav")})
            self.assertEqual(response.status_code,202)
            mid=response.json()["id"]
            result=c.get("/api/meetings/"+mid,headers=h).json()
            self.assertEqual(result["status"],"completed")
            self.assertEqual(result["segments"][0]["speaker"],"Speaker 1")
            self.assertEqual(c.get("/api/meetings/"+mid+"/audio",headers=h).content,b"mock bytes")
            self.assertEqual(c.delete("/api/meetings/"+mid,headers=h).status_code,200)
    def test_evidence_validation(self):
        seg={"id":"1","text":"I will send it by Friday.","speaker":"Speaker 1","start_time":0}
        raw={"actions":[{"segment_id":"1","evidence":"I will send it by Friday.","owner":"Alice","deadline":"Monday"},{"segment_id":"1","evidence":"Invented quote"}]}
        result=validate(raw,[seg])
        self.assertEqual(len(result["actions"]),1)
        self.assertEqual(result["actions"][0]["deadline"],"Unspecified")
        self.assertEqual(result["actions"][0]["owner"],"Speaker 1")
if __name__=="__main__":unittest.main()
