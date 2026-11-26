import os
import json
import base64
import logging
import time
import dotenv
import fastapi
import pymysql
from fastapi import Body, Header, HTTPException, Depends
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from typing import List, Optional
import bcrypt
import jwt
from datetime import datetime, timedelta, timezone


# ---------------------------------------------------------------- models
class WidgetIn(BaseModel):
    id: str
    type: str
    title: str
    metric: str
    start: Optional[str] = None
    end: Optional[str] = None
    realtime: Optional[bool] = None

class ComputerIn(BaseModel):
    id: str
    name: str
    widgets: List[WidgetIn] = []

class WorkspaceIn(BaseModel):
    id: Optional[str] = None
    name: str
    computers: List[ComputerIn] = []

class LoginIn(BaseModel):
    email: str
    password: str


# ---------------------------------------------------------------- config
dotenv.load_dotenv()
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("heartbeat")

app = fastapi.FastAPI(title="Server Heartbeat API", version="0.0.1")

SECRET_KEY = os.environ.get("HB_SECRET", "change-me-to-a-long-random-string")
ALGORITHM  = "HS256"
TTL_HOURS  = 24


# ---------------------------------------------------------------- auth
def make_token(user_id: int) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(hours=TTL_HOURS),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM) 

def resolve_token(token: str) -> Optional[int]:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM]) 
        return int(payload["sub"])
    except jwt.PyJWTError: 
        return None

def get_current_user(authorization: str = Header(None)) -> int:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing token")
    uid = resolve_token(authorization[7:])
    if uid is None:
        raise HTTPException(401, "Invalid token")
    return uid


# ---------------------------------------------------------------- db
def get_conn():
    return pymysql.connect(
        host="localhost",
        user=os.getenv("db_user", ""),
        password=os.getenv("db_pass", ""),
        database="computerheartbeatproj",
    )


# ---------------------------------------------------------------- crypto / validation
with open("secret.key", "rb") as _f:
    _key = base64.urlsafe_b64decode(_f.read().strip())
aesgcm = AESGCM(_key)

def decryption(payload: str) -> dict:
    raw = base64.urlsafe_b64decode(payload)
    nonce, encrypted = raw[:12], raw[12:]
    return json.loads(aesgcm.decrypt(nonce, encrypted, None))

def check_json(s: dict) -> bool:
    REQUIRED = ["CompID", "CompName", "CPU_pct", "MEM_use", "MEM_tot",
                "DSK_use", "DSK_tot", "NET_con", "NET_use", "SYS_ctm", "SYS_tmz"]
    return all(k in s for k in REQUIRED)


# ---------------------------------------------------------------- report storage
def _insert_heartbeat(cur, s: dict):
    cur.execute("INSERT INTO ComputerCPUUse (CompID, SysTime, CPUUse) VALUES (%s, %s, %s)",
                (s["CompID"], s["SYS_ctm"], s["CPU_pct"]))
    cur.execute("INSERT INTO ComputerMemUse (CompID, SysTime, MemUse) VALUES (%s, %s, %s)",
                (s["CompID"], s["SYS_ctm"], s["MEM_use"]))
    cur.execute("INSERT INTO ComputerDskUse (CompID, SysTime, DskUse) VALUES (%s, %s, %s)",
                (s["CompID"], s["SYS_ctm"], s["DSK_use"]))
    for card, speed in zip(s["NET_con"], s["NET_use"]):
        cur.execute("INSERT INTO ComputerNetConnection (CompID, ConnID, SysTime, Speed) "
                    "VALUES (%s, %s, %s, %s)", (s["CompID"], card, s["SYS_ctm"], speed))
    cur.execute("INSERT INTO ComputerLastHeartbeat (CompID, SysTime) VALUES (%s, %s) "
                "ON DUPLICATE KEY UPDATE SysTime=%s", (s["CompID"], s["SYS_ctm"], s["SYS_ctm"]))

def add_computer_to_db(s: dict):
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute("INSERT INTO ComputerName (CompID, CompName) VALUES (%s, %s) "
                    "ON DUPLICATE KEY UPDATE CompName=%s", (s["CompID"], s["CompName"], s["CompName"]))
        cur.execute("INSERT INTO ComputerTimeZone (CompID, CompTZ) VALUES (%s, %s) "
                    "ON DUPLICATE KEY UPDATE CompTZ=%s", (s["CompID"], s["SYS_tmz"], s["SYS_tmz"]))
        cur.execute("INSERT INTO ComputerMemTotal (CompID, TotalMem) VALUES (%s, %s) "
                    "ON DUPLICATE KEY UPDATE TotalMem=%s", (s["CompID"], s["MEM_tot"], s["MEM_tot"]))
        cur.execute("INSERT INTO ComputerDskTotal (CompID, TotalDsk) VALUES (%s, %s) "
                    "ON DUPLICATE KEY UPDATE TotalDsk=%s", (s["CompID"], s["DSK_tot"], s["DSK_tot"]))
        _insert_heartbeat(cur, s)
        conn.commit()
        cur.close()
    except Exception:
        log.exception("add_computer_to_db failed")
        raise
    finally:
        conn.close()

def send_report_to_db(s: dict):
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute("UPDATE ComputerMemTotal SET TotalMem=%s WHERE CompID=%s", (s["MEM_tot"], s["CompID"]))
        cur.execute("UPDATE ComputerDskTotal SET TotalDsk=%s WHERE CompID=%s", (s["DSK_tot"], s["CompID"]))
        _insert_heartbeat(cur, s)
        conn.commit()
        cur.close()
    except Exception:
        log.exception("send_report_to_db failed")
        raise
    finally:
        conn.close()

@app.post("/report", status_code=202)
def report(item_raw: str = Body(...)):
    try:
        item = decryption(item_raw)
    except Exception:
        raise HTTPException(400, "Could not decrypt report")
    if not check_json(item):
        raise HTTPException(400, "Missing required fields")
    try:
        conn = get_conn()
        cur = conn.cursor()
        cur.execute("SELECT 1 FROM ComputerName WHERE CompID=%s", (item["CompID"],))
        exists = cur.fetchone() is not None
        cur.close()
        conn.close()
        (send_report_to_db if exists else add_computer_to_db)(item)
    except HTTPException:
        raise
    except Exception:
        log.exception("report failed")
        raise HTTPException(500, "Failed to store report")
    return {"status": "accepted"}


# ---------------------------------------------------------------- app shell
@app.get("/")
def root():
    return {"status": "ok"}

@app.get("/dashboard", response_class=HTMLResponse)
def dashboard():
    with open("dashboard.html", encoding="utf-8") as f:
        return f.read()


# ---------------------------------------------------------------- auth endpoints
@app.post("/api/login")
def login(body: LoginIn):
    email = body.email.strip().lower()
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute("SELECT UserID, UserPassHash FROM Users WHERE UserEmail = %s", (email,))
        row = cur.fetchone()
        cur.close()
    finally:
        conn.close()
    if not row:
        raise HTTPException(401, "Invalid email or password")
    user_id, stored_hash = row[0], row[1].encode("utf-8")
    print(stored_hash,body.password.encode("utf-8"))
    print(type(stored_hash))
    print(repr(stored_hash))
    print(len(stored_hash))
    print("EMAIL:", body.email)
    print("PASSWORD:", repr(body.password))
    print("PASSWORD LEN:", len(body.password))

    print("USER FOUND:", user_id is not None)

    print("STORED HASH TYPE:", type(stored_hash))
    print("STORED HASH:", repr(stored_hash))
    print("STORED HASH LEN:", len(stored_hash) if stored_hash else None)

    if isinstance(stored_hash, str):
        stored_hash = stored_hash.encode("utf-8")

    ok = bool(
        stored_hash is not None
        and bcrypt.checkpw(body.password.encode("utf-8"), stored_hash)
    )

    print("BCRYPT RESULT:", ok)

    if not ok:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if isinstance(stored_hash, str):
        stored_hash = stored_hash.encode("utf-8")

    if not bcrypt.checkpw(body.password.encode("utf-8"), stored_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return {"token": make_token(user_id)}

@app.get("/api/me")
def api_me(user_id: int = Depends(get_current_user)):
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute("SELECT UserEmail FROM Users WHERE UserID = %s", (user_id,))
        row = cur.fetchone()
        cur.close()
    finally:
        conn.close()
    return {"user_id": user_id, "email": row[0] if row else None}

@app.post("/api/logout")
def api_logout(user_id: int = Depends(get_current_user)):
    return {"ok": True}


# ---------------------------------------------------------------- dashboard data
def latest_value(cursor, comp_id, metric,is_pct:bool=False):
    if metric == "cpu": #Unchanged for pct
        cursor.execute("SELECT CPUUse FROM ComputerCPUUse WHERE CompID=%s ORDER BY SysTime DESC LIMIT 1", (comp_id,))
        row = cursor.fetchone()
        return row[0] if row else None
    if metric == "mem":
        cursor.execute("SELECT u.MemUse, t.TotalMem FROM ComputerMemUse u "
                       "JOIN ComputerMemTotal t ON t.CompID=u.CompID "
                       "WHERE u.CompID=%s ORDER BY u.SysTime DESC LIMIT 1", (comp_id,))
        row = cursor.fetchone()
        if is_pct:
            return round(row[0] / row[1] * 100, 1) if row and row[1] else None
        return round(row[0] / 1_000_000_000,2) if row and row[1] else None
    if metric == "dsk":
        cursor.execute("SELECT u.DskUse, t.TotalDsk FROM ComputerDskUse u "
                       "JOIN ComputerDskTotal t ON t.CompID=u.CompID "
                       "WHERE u.CompID=%s ORDER BY u.SysTime DESC LIMIT 1", (comp_id,))
        row = cursor.fetchone()
        if is_pct:
            return round(row[0] / row[1] * 100, 1) if row and row[1] else None
        return round(row[0] / 1_000_000_000,2) if row and row[1] else None
    if metric == "net":
        cursor.execute("SELECT Speed FROM ComputerNetConnection WHERE CompID=%s ORDER BY SysTime DESC LIMIT 1", (comp_id,))
        row = cursor.fetchone()
        return row[0] if row else None
    return None

def build_workspace(cursor, ws_id, setup_raw):
    setup = json.loads(setup_raw) if isinstance(setup_raw, str) else (setup_raw or {})
    out_computers = []
    for comp in setup.get("computers", []):
        comp_id = comp.get("id")
        out_widgets = []
        for w in comp.get("widgets", []):
            metric = w.get("metric", "")
            val = latest_value(cursor, comp_id, metric,w.get("type") == 'pct')
            out_w = dict(w)
            if w.get("type") == "num" or w.get("type") == "pct":
                out_w["value"] = val
            elif w.get("type") == "chart":
                out_w["series"] = [val]
            elif w.get("type") == "table":
                out_w["rows"] = [{"metric": metric, "value": val}]
            out_widgets.append(out_w)
        out_computers.append({"id": comp_id, "name": comp.get("name", comp_id), "widgets": out_widgets})
    return {"name": setup.get("name", ws_id), "computers": out_computers}


# ---------------------------------------------------------------- workspace CRUD (user-scoped)
def _owns(cur, ws_id: str, user_id: int) -> bool:
    cur.execute("SELECT 1 FROM UserWorkspace WHERE workspaceID=%s AND UserID=%s", (ws_id, user_id))
    return cur.fetchone() is not None

@app.get("/api/workspaces")
def api_workspaces(user_id: int = Depends(get_current_user)):
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT sw.workspaceID, sw.workspaceSetup "
            "FROM ServerWorkspaces sw "
            "JOIN UserWorkspace uw ON uw.workspaceID = sw.workspaceID "
            "WHERE uw.UserID = %s",
            (user_id,),
        )
        result = {ws_id: build_workspace(cur, ws_id, setup) for ws_id, setup in cur.fetchall()}
        cur.close()
        return result
    except Exception:
        log.exception("api_workspaces failed")
        raise HTTPException(500, "Failed to load workspaces")
    finally:
        conn.close()

@app.get("/api/workspaces/{ws_id}")
def api_workspace(ws_id: str, user_id: int = Depends(get_current_user)):
    conn = get_conn()
    try:
        cur = conn.cursor()
        if not _owns(cur, ws_id, user_id):
            cur.close()
            raise HTTPException(404, "Workspace not found")
        cur.execute("SELECT workspaceSetup FROM ServerWorkspaces WHERE workspaceID=%s", (ws_id,))
        row = cur.fetchone()
        if not row:
            cur.close()
            raise HTTPException(404, "Workspace not found")
        result = build_workspace(cur, ws_id, row[0])
        cur.close()
        return result
    except HTTPException:
        raise
    except Exception:
        log.exception("api_workspace failed")
        raise HTTPException(500, "Failed to load workspace")
    finally:
        conn.close()

@app.post("/api/workspaces", status_code=201)
def create_workspace(body: WorkspaceIn, user_id: int = Depends(get_current_user)):
    ws_id = body.id or ("ws" + str(int(time.time())))
    setup = {"name": body.name, "computers": [c.model_dump() for c in body.computers]}
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO ServerWorkspaces (workspaceID, workspaceSetup) VALUES (%s, %s) "
            "ON DUPLICATE KEY UPDATE workspaceSetup = VALUES(workspaceSetup)",
            (ws_id, json.dumps(setup)),
        )
        if not _owns(cur, ws_id, user_id):
            cur.execute("INSERT INTO UserWorkspace (workspaceID, UserID) VALUES (%s, %s)", (ws_id, user_id))
        conn.commit()
        cur.close()
    except Exception:
        log.exception("create_workspace failed")
        raise HTTPException(500, "Failed to create workspace")
    finally:
        conn.close()
    return {"id": ws_id, "name": body.name, "computers": []}

@app.put("/api/workspaces/{ws_id}")
def update_workspace(ws_id: str, body: WorkspaceIn, user_id: int = Depends(get_current_user)):
    setup = {"name": body.name, "computers": [c.model_dump() for c in body.computers]}
    conn = get_conn()
    try:
        cur = conn.cursor()
        if not _owns(cur, ws_id, user_id):
            cur.close()
            raise HTTPException(404, "Workspace not found")
        cur.execute(
            "INSERT INTO ServerWorkspaces (workspaceID, workspaceSetup) VALUES (%s, %s) "
            "ON DUPLICATE KEY UPDATE workspaceSetup = VALUES(workspaceSetup)",
            (ws_id, json.dumps(setup)),
        )
        conn.commit()
        result = build_workspace(cur, ws_id, setup)
        cur.close()
        return result
    except HTTPException:
        raise
    except Exception:
        log.exception("update_workspace failed")
        raise HTTPException(500, "Failed to update workspace")
    finally:
        conn.close()

@app.delete("/api/workspaces/{ws_id}")
def delete_workspace(ws_id: str, user_id: int = Depends(get_current_user)):
    conn = get_conn()
    try:
        cur = conn.cursor()
        if not _owns(cur, ws_id, user_id):
            cur.close()
            raise HTTPException(404, "Workspace not found")
        cur.execute("SELECT COUNT(*) FROM UserWorkspace WHERE workspaceID=%s", (ws_id,))
        refs = cur.fetchone()[0] # type: ignore
        cur.execute("DELETE FROM UserWorkspace WHERE workspaceID=%s AND UserID=%s", (ws_id, user_id))
        if refs == 1:
            cur.execute("DELETE FROM ServerWorkspaces WHERE workspaceID=%s", (ws_id,))
        conn.commit()
        cur.close()
    except HTTPException:
        raise
    except Exception:
        log.exception("delete_workspace failed")
        raise HTTPException(500, "Failed to delete workspace")
    finally:
        conn.close()
    return Response(status_code=204)


# ---------------------------------------------------------------- computers
@app.get("/api/computers")
def api_computers(user_id: int = Depends(get_current_user)):
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute("SELECT CompID FROM ComputerName")
        result = [r[0] for r in cur.fetchall()]
        cur.close()
        return result
    except Exception:
        log.exception("api_computers failed")
        raise HTTPException(500, "Failed to load computers")
    finally:
        conn.close()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)