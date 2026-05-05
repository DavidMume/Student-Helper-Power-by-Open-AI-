"""
StudentHelper – FastAPI backend
Serves the chat API and static frontend.
Can be run directly for browser-based development (port 8000),
or imported by desktop.py which wraps it in a pywebview window (port 48000).
"""

import os
import sys
from pathlib import Path
from dotenv import load_dotenv


def _env_path() -> Path:
    """Locate .env: next to the exe when frozen, project root for dev."""
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).parent / ".env"
    return Path(__file__).resolve().parent / ".env"


# Load .env before ALL other imports so every module sees the env vars
load_dotenv(_env_path())


import uuid
import secrets
import csv
import io
import traceback
import logging
from datetime import date, timedelta, timezone

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("studenthelper")

from fastapi import FastAPI, Request, Depends, HTTPException, Query
from fastapi.responses import FileResponse, RedirectResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func
from pydantic import BaseModel
from sqlalchemy.orm import Session
from starlette.middleware.sessions import SessionMiddleware

import auth
import models
from database import Base, engine, get_db, run_migrations


# ── Config (all values come from .env) ────────────────────────────────────────

APP_NAME          = os.environ.get("APP_NAME",              "StudentHelper")
INSTITUTION_NAME  = os.environ.get("INSTITUTION_NAME",      "Your Institution")
INSTITUTION_SHORT = os.environ.get("INSTITUTION_SHORT_NAME", "YourSchool")
ALLOWED_DOMAIN    = os.environ.get("ALLOWED_DOMAIN",         "@your-institution.edu")
PRIMARY_COLOR     = os.environ.get("PRIMARY_COLOR",          "#31006E")
SECONDARY_COLOR   = os.environ.get("SECONDARY_COLOR",        "#5C1F9A")
LOGO_URL          = os.environ.get("LOGO_URL",               "/static/images/logo-center.svg")
SUPPORT_EMAIL     = os.environ.get("SUPPORT_EMAIL",          "support@your-institution.edu")
ADMIN_PASSWORD    = os.environ.get("ADMIN_PASSWORD",         "")
REDIRECT_URI      = os.environ.get("REDIRECT_URI",           "http://localhost:8000/auth/callback")
MAX_HISTORY       = int(os.environ.get("MAX_HISTORY",        "40"))

_default_system_prompt = (
    f"You are {APP_NAME}, a Student Learning Assistant at {INSTITUTION_NAME}. "
    "You will NOT do homework or assignments for students. Instead explain concepts, "
    "ask guiding questions, and help them think critically. "
    "Always be encouraging and supportive."
)
SYSTEM_PROMPT = os.environ.get("SYSTEM_PROMPT") or _default_system_prompt


# ── Path helpers ──────────────────────────────────────────────────────────────

def _data_dir() -> Path:
    """Writable dir for DB: %APPDATA%/<APP_NAME> when frozen, project root for dev."""
    if getattr(sys, 'frozen', False):
        d = Path(os.environ.get("APPDATA", "")) / APP_NAME
        d.mkdir(parents=True, exist_ok=True)
        return d
    return Path(__file__).resolve().parent


def _static_dir() -> Path:
    """Bundled read-only assets: sys._MEIPASS/static when frozen."""
    if getattr(sys, 'frozen', False):
        return Path(sys._MEIPASS) / "static"  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent / "static"


# ── Bootstrap ─────────────────────────────────────────────────────────────────

Base.metadata.create_all(bind=engine)
run_migrations()

app = FastAPI(title=APP_NAME)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    tb = traceback.format_exc()
    log.error("UNHANDLED EXCEPTION on %s %s\n%s", request.method, request.url, tb)
    return JSONResponse(status_code=500, content={"detail": str(exc), "traceback": tb})

app.add_middleware(
    SessionMiddleware,
    secret_key=os.environ.get("SESSION_SECRET", "change-this-to-a-long-random-string"),
    https_only=False,
    same_site="lax",   # allows cookies on top-level redirects (OAuth callback)
    max_age=86400,     # 24 hours
)

# In-memory store for pending OAuth sessions  {state -> {status, student_id, error_msg}}
_auth_sessions: dict = {}


# ── OpenAI client (supports standard OpenAI and Azure OpenAI) ─────────────────

def _openai_client():
    """Return a configured OpenAI client. Prefers standard OpenAI; falls back to Azure."""
    if os.environ.get("OPENAI_API_KEY"):
        from openai import OpenAI
        return OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    from openai import AzureOpenAI
    return AzureOpenAI(
        azure_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
        api_key=os.environ["AZURE_OPENAI_API_KEY"],
        api_version=os.environ.get("AZURE_OPENAI_API_VERSION", "2024-02-01"),
    )


def _model_name() -> str:
    """Model or deployment name: OPENAI_MODEL > AZURE_OPENAI_DEPLOYMENT_NAME > gpt-4o."""
    return (
        os.environ.get("OPENAI_MODEL")
        or os.environ.get("AZURE_OPENAI_DEPLOYMENT_NAME")
        or "gpt-4o"
    )


# ── Helpers ───────────────────────────────────────────────────────────────────

def get_current_student(
    request: Request,
    db: Session = Depends(get_db),
) -> models.Student:
    student_id = request.session.get("student_id")
    if not student_id:
        raise HTTPException(status_code=401, detail="Not authenticated")
    student = db.get(models.Student, student_id)
    if not student:
        request.session.clear()
        raise HTTPException(status_code=401, detail="Student not found")
    return student


# ── Config endpoint (frontend reads this for branding/theme) ──────────────────

@app.get("/api/config")
async def api_config():
    return {
        "app_name":          APP_NAME,
        "institution_name":  INSTITUTION_NAME,
        "institution_short": INSTITUTION_SHORT,
        "primary_color":     PRIMARY_COLOR,
        "secondary_color":   SECONDARY_COLOR,
        "logo_url":          LOGO_URL,
        "support_email":     SUPPORT_EMAIL,
        "allowed_domain":    ALLOWED_DOMAIN,
    }


# ── Auth routes ───────────────────────────────────────────────────────────────

@app.get("/auth/login")
async def login():
    return RedirectResponse(auth.build_auth_url(REDIRECT_URI))


@app.get("/auth/callback")
async def callback(
    request: Request,
    code: str | None = None,
    error: str | None = None,
    error_description: str | None = None,
    db: Session = Depends(get_db),
):
    log.info("AUTH CALLBACK from %s | code=%s | error=%s",
             request.client.host if request.client else "?",
             bool(code), error)

    if error:
        msg = (error_description or error).replace(" ", "+")
        log.warning("Auth error from Microsoft: %s — %s", error, error_description)
        return RedirectResponse(f"/?error={msg}")
    if not code:
        return RedirectResponse("/?error=Missing+authorisation+code")

    try:
        result = auth.acquire_token(code, REDIRECT_URI)
    except Exception:
        log.error("acquire_token raised:\n%s", traceback.format_exc())
        return RedirectResponse("/?error=Token+acquisition+failed")

    log.info("MSAL result keys: %s", list(result.keys()))

    if "error" in result:
        desc = result.get("error_description", result["error"])
        log.warning("MSAL error: %s — %s", result["error"], desc)
        return RedirectResponse(f"/?error={desc.replace(' ', '+')}")

    claims: dict = result.get("id_token_claims", {})
    microsoft_id = claims.get("oid") or claims.get("sub")
    name  = claims.get("name", "Student")
    email = (claims.get("preferred_username") or claims.get("email", "")).lower().strip()

    log.info("Claims — microsoft_id=%s email=%s name=%s", microsoft_id, email, name)

    if not microsoft_id:
        return RedirectResponse("/?error=Could+not+retrieve+user+identity")

    # ── Domain restriction ────────────────────────────────────────────────────
    if ALLOWED_DOMAIN and not email.endswith(ALLOWED_DOMAIN):
        log.warning("Rejected login from unauthorised email: %s", email)
        domain_display = ALLOWED_DOMAIN.replace("@", "%40")
        return RedirectResponse(
            f"/?error=Please+use+your+institution+account+({domain_display})"
        )

    # ── Upsert student record ─────────────────────────────────────────────────
    try:
        student = (
            db.query(models.Student)
            .filter(models.Student.microsoft_id == microsoft_id)
            .first()
        )
        if student:
            student.name  = name
            student.email = email
        else:
            student = models.Student(microsoft_id=microsoft_id, name=name, email=email)
            db.add(student)
        db.commit()
        db.refresh(student)
    except Exception:
        log.error("DB upsert failed:\n%s", traceback.format_exc())
        return RedirectResponse("/?error=Database+error+during+login")

    log.info("Student upserted: id=%s email=%s", student.id, email)

    request.session["student_id"] = int(student.id)
    request.session["session_id"] = str(uuid.uuid4())
    log.info("Session set for student_id=%s, redirecting to /", student.id)
    return RedirectResponse("/")


@app.post("/auth/logout")
async def logout(request: Request):
    request.session.clear()
    return JSONResponse({"ok": True})


@app.get("/auth/me")
async def me(student: models.Student = Depends(get_current_student)):
    return {"id": student.id, "name": student.name, "email": student.email}


# ── Polling-based auth (for pywebview client) ─────────────────────────────────

@app.get("/auth/login-url")
async def login_url():
    """Returns a Microsoft auth URL and a state token for the polling flow."""
    state = secrets.token_urlsafe(16)
    _auth_sessions[state] = {"status": "pending", "student_id": None, "error_msg": None}
    url = auth.build_auth_url(REDIRECT_URI, state=state)
    return {"url": url, "state": state}


class ExchangeRequest(BaseModel):
    code: str
    state: str


@app.post("/auth/exchange")
async def exchange(req: ExchangeRequest, db: Session = Depends(get_db)):
    """Called by the mini localhost server on the student PC after catching the OAuth callback."""
    if req.state not in _auth_sessions:
        raise HTTPException(status_code=400, detail="Unknown or expired state")

    try:
        result = auth.acquire_token(req.code, REDIRECT_URI)
    except Exception:
        log.error("exchange acquire_token failed:\n%s", traceback.format_exc())
        _auth_sessions[req.state].update({"status": "error", "error_msg": "Token acquisition failed"})
        return {"ok": False}

    if "error" in result:
        msg = result.get("error_description", result["error"])
        log.warning("exchange MSAL error: %s", msg)
        _auth_sessions[req.state].update({"status": "error", "error_msg": msg})
        return {"ok": False}

    claims: dict = result.get("id_token_claims", {})
    microsoft_id = claims.get("oid") or claims.get("sub")
    name  = claims.get("name", "Student")
    email = (claims.get("preferred_username") or claims.get("email", "")).lower().strip()

    log.info("exchange claims — microsoft_id=%s email=%s", microsoft_id, email)

    if not microsoft_id:
        _auth_sessions[req.state].update({"status": "error", "error_msg": "Could not retrieve user identity"})
        return {"ok": False}

    if ALLOWED_DOMAIN and not email.endswith(ALLOWED_DOMAIN):
        log.warning("exchange rejected unauthorised email: %s", email)
        _auth_sessions[req.state].update({
            "status": "error",
            "error_msg": f"Please use your institution account ({ALLOWED_DOMAIN})",
        })
        return {"ok": False}

    try:
        student = (
            db.query(models.Student)
            .filter(models.Student.microsoft_id == microsoft_id)
            .first()
        )
        if student:
            student.name  = name
            student.email = email
        else:
            student = models.Student(microsoft_id=microsoft_id, name=name, email=email)
            db.add(student)
        db.commit()
        db.refresh(student)
    except Exception:
        log.error("exchange DB upsert failed:\n%s", traceback.format_exc())
        _auth_sessions[req.state].update({"status": "error", "error_msg": "Database error during login"})
        return {"ok": False}

    _auth_sessions[req.state].update({"status": "authenticated", "student_id": int(student.id)})
    log.info("exchange complete for student_id=%s", student.id)
    return {"ok": True}


@app.get("/auth/status/{state}")
async def auth_status(state: str):
    """Frontend polls this until status is 'authenticated' or 'error'."""
    data = _auth_sessions.get(state)
    if not data:
        return {"status": "unknown"}
    return {"status": data["status"], "error_msg": data.get("error_msg")}


@app.get("/auth/complete/{state}")
async def auth_complete(state: str, request: Request):
    """Frontend navigates here to claim the session cookie after polling success."""
    data = _auth_sessions.pop(state, None)
    if not data or data["status"] != "authenticated":
        return RedirectResponse("/?error=Authentication+failed+or+session+expired")
    request.session["student_id"] = data["student_id"]
    request.session["session_id"] = str(uuid.uuid4())
    log.info("auth_complete: session set for student_id=%s", data["student_id"])
    return RedirectResponse("/")


# ── Chat routes ───────────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    message: str


@app.post("/api/chat")
async def chat(
    req: ChatRequest,
    request: Request,
    student: models.Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    try:
        session_id = request.session.get("session_id", str(uuid.uuid4()))

        # Load recent history (last MAX_HISTORY rows ≈ MAX_HISTORY/2 back-and-forth exchanges)
        recent = (
            db.query(models.ChatLog)
            .filter(models.ChatLog.student_id == student.id)
            .order_by(models.ChatLog.timestamp.desc())
            .limit(MAX_HISTORY)
            .all()
        )
        recent.reverse()

        conversation = [{"role": "system", "content": SYSTEM_PROMPT}]
        for entry in recent:
            conversation.append({"role": entry.role, "content": entry.message})
        conversation.append({"role": "user", "content": req.message})

        # Persist student message
        db.add(models.ChatLog(
            student_id=student.id,
            role="user",
            message=req.message,
            session_id=session_id,
        ))
        db.commit()

        # Call OpenAI
        response = _openai_client().chat.completions.create(
            model=_model_name(),
            messages=conversation,
        )
        reply: str = response.choices[0].message.content or ""
        tokens: int | None = response.usage.total_tokens if response.usage else None

        # Persist assistant response
        db.add(models.ChatLog(
            student_id=student.id,
            role="assistant",
            message=reply,
            tokens_used=tokens,
            session_id=session_id,
        ))
        db.commit()

        return {"reply": reply, "tokens": tokens}

    except HTTPException:
        raise
    except Exception as exc:
        tb = traceback.format_exc()
        print("ERROR in /api/chat:\n", tb, flush=True)
        raise HTTPException(status_code=500, detail=f"{type(exc).__name__}: {exc}")


@app.get("/api/history")
async def history(
    student: models.Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    logs = (
        db.query(models.ChatLog)
        .filter(models.ChatLog.student_id == student.id)
        .order_by(models.ChatLog.timestamp.asc())
        .limit(50)
        .all()
    )
    return [
        {"role": entry.role, "message": entry.message, "timestamp": entry.timestamp.isoformat()}
        for entry in logs
    ]


# ── Admin panel ───────────────────────────────────────────────────────────────

def _require_admin(request: Request) -> None:
    if not request.session.get("admin"):
        raise HTTPException(status_code=401, detail="Admin authentication required")


class AdminLoginRequest(BaseModel):
    password: str


@app.get("/admin")
async def admin_panel():
    return FileResponse(STATIC / "admin.html")


@app.post("/admin/login")
async def admin_login(req: AdminLoginRequest, request: Request):
    if not ADMIN_PASSWORD:
        raise HTTPException(status_code=503, detail="ADMIN_PASSWORD not configured in .env")
    if not secrets.compare_digest(req.password, ADMIN_PASSWORD):
        raise HTTPException(status_code=401, detail="Incorrect password")
    request.session["admin"] = True
    return {"ok": True}


@app.post("/admin/logout")
async def admin_logout(request: Request):
    request.session.pop("admin", None)
    return {"ok": True}


@app.get("/admin/api/stats")
async def admin_stats(request: Request, db: Session = Depends(get_db)):
    _require_admin(request)
    today    = date.today().isoformat()
    week_ago = (date.today() - timedelta(days=7)).isoformat()
    return {
        "total_students": db.query(func.count(models.Student.id)).scalar(),
        "messages_today": db.query(func.count(models.ChatLog.id))
                            .filter(models.ChatLog.timestamp >= today).scalar(),
        "messages_week":  db.query(func.count(models.ChatLog.id))
                            .filter(models.ChatLog.timestamp >= week_ago).scalar(),
        "tokens_week":    db.query(func.sum(models.ChatLog.tokens_used))
                            .filter(models.ChatLog.timestamp >= week_ago).scalar() or 0,
    }


@app.get("/admin/api/students")
async def admin_students(request: Request, db: Session = Depends(get_db)):
    _require_admin(request)
    rows = (
        db.query(
            models.Student,
            func.count(models.ChatLog.id).label("message_count"),
            func.max(models.ChatLog.timestamp).label("last_active"),
        )
        .outerjoin(models.ChatLog, models.ChatLog.student_id == models.Student.id)
        .group_by(models.Student.id)
        .order_by(func.max(models.ChatLog.timestamp).desc())
        .all()
    )
    return [
        {
            "id":            s.id,
            "name":          s.name,
            "email":         s.email,
            "created_at":    s.created_at.isoformat() if s.created_at else None,
            "message_count": count or 0,
            "last_active":   last.isoformat() if last else None,
        }
        for s, count, last in rows
    ]


@app.get("/admin/api/messages")
async def admin_messages(
    request: Request,
    limit: int = Query(default=50, le=500),
    student_id: int | None = None,
    db: Session = Depends(get_db),
):
    _require_admin(request)
    q = (
        db.query(models.ChatLog, models.Student)
        .join(models.Student, models.ChatLog.student_id == models.Student.id)
        .order_by(models.ChatLog.timestamp.desc())
    )
    if student_id:
        q = q.filter(models.ChatLog.student_id == student_id)
    return [
        {
            "id":           entry.id,
            "student_id":   entry.student_id,
            "student_name": student.name,
            "role":         entry.role,
            "message":      entry.message,
            "timestamp":    entry.timestamp.isoformat(),
            "tokens":       entry.tokens_used,
        }
        for entry, student in q.limit(limit).all()
    ]


@app.get("/admin/export/csv")
async def admin_export_csv(request: Request, db: Session = Depends(get_db)):
    _require_admin(request)
    rows = (
        db.query(models.ChatLog, models.Student)
        .join(models.Student, models.ChatLog.student_id == models.Student.id)
        .order_by(models.ChatLog.timestamp.asc())
        .all()
    )
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id", "student_name", "email", "role", "message", "timestamp", "tokens_used"])
    for entry, student in rows:
        writer.writerow([
            entry.id, student.name, student.email, entry.role,
            entry.message, entry.timestamp.isoformat(), entry.tokens_used or 0,
        ])
    buf.seek(0)
    filename = INSTITUTION_SHORT.lower().replace(" ", "_") + "_chat_logs.csv"
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


# ── Static / root ─────────────────────────────────────────────────────────────

STATIC = _static_dir()


@app.get("/")
async def root():
    return FileResponse(STATIC / "index.html")


# Mount AFTER all routes so it doesn't shadow them
app.mount("/static", StaticFiles(directory=STATIC), name="static")


# ── Dev entrypoint (browser mode) ────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("APP_PORT", "8000"))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=True)
