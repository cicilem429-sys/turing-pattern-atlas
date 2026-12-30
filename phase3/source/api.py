import io
import re
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from PIL import UnidentifiedImageError

from .agent import Agent, Options
from .provider import APIError, settings

WEB = Path(__file__).parent / "web"


def create_app(agent=None):
    a = agent or Agent()
    db = a.db
    app = FastAPI(title="PatternAgent", docs_url=None, redoc_url=None)

    @app.middleware("http")
    async def local(request: Request, call_next):
        host = request.headers.get("host", "")
        origin = request.headers.get("origin")
        if (
            not re.fullmatch(r"(127\.0\.0\.1|localhost|testserver)(:\d+)?", host)
            or (origin and origin != "http://" + host)
            or request.headers.get("sec-fetch-site") == "cross-site"
        ):
            return JSONResponse({"detail": "只接受本机同源请求"}, 403)
        if int(request.headers.get("content-length") or 0) > 10_000_000:
            return JSONResponse({"detail": "上传文件过大"}, 413)
        resp = await call_next(request)
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob:; frame-ancestors 'none'"
        )
        return resp

    @app.exception_handler(ValueError)
    @app.exception_handler(APIError)
    @app.exception_handler(UnidentifiedImageError)
    def bad(request, e):
        return JSONResponse({"detail": str(e)[:300]}, 400)

    @app.get("/")
    def index():
        return FileResponse(WEB / "index.html")

    @app.get("/api/settings")
    def config():
        return {**settings(), "usage": db.usage()}

    @app.post("/api/check")
    def check():
        return a.provider.check()

    @app.get("/api/sessions")
    def sessions():
        return db.sessions()

    @app.post("/api/sessions")
    def new(title: str = Form("新研究")):
        return dict(id=db.new(title[:80]))

    @app.patch("/api/sessions/{sid}")
    def rename(sid: str, title: str = Form(...)):
        db.rename(sid, title[:80])
        return {"ok": True}

    @app.get("/api/sessions/{sid}")
    def history(sid: str):
        return db.rows(
            "SELECT id,state,question,answer,image,error,created,progress,json_extract(opts,'$.contract') IS NULL AS legacy FROM jobs WHERE sid=? ORDER BY created",
            sid,
        )

    @app.get("/api/sessions/{sid}/experiments")
    def experiments(sid: str):
        return db.experiments(sid)

    @app.post("/api/chat")
    def send(
        message: str = Form(...),
        session_id: str | None = Form(None),
        image: UploadFile | None = File(None),
        options: str = Form("{}"),
    ):
        opts = Options.model_validate_json(options)
        r = a.send(
            message,
            session_id,
            io.BytesIO(image.file.read()) if image else None,
            opts.model_dump(),
            True,
        )
        return dict(id=r["id"], sid=r["sid"])

    @app.get("/api/tasks/{j}")
    def task(j: str):
        r = db.job(j)
        r.pop("messages")
        return dict(**r, usage=db.usage(j))

    @app.get("/api/tasks/{j}/events")
    def events(j: str):
        return db.events(j)

    @app.post("/api/tasks/{j}/{action}")
    def control(j: str, action: str):
        return {"state": a.control(j, action)["state"]}

    @app.get("/files/{filename:path}")
    def artifact(filename: str):
        if not re.fullmatch(
            r"[0-9a-f]{16}(\.png|/(pattern\.png|evolution\.gif|fields\.npz|result\.json|report\.md|audit\.json))",
            filename,
        ):
            raise HTTPException(404)
        path = db.root / filename
        if not path.is_file() or not path.resolve().is_relative_to(db.root.resolve()):
            raise HTTPException(404)
        return FileResponse(path)

    app.mount("/static", StaticFiles(directory=WEB))
    return app
