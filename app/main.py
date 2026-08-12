from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.requests import Request

from app.api.routes import router
from app.core.config import BASE_DIR, load_config

app = FastAPI(title="DC AI")
app.include_router(router)

static_dir = BASE_DIR / "app" / "static"
template_dir = BASE_DIR / "app" / "templates"

app.mount("/static", StaticFiles(directory=static_dir), name="static")
templates = Jinja2Templates(directory=str(template_dir))


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    cfg = load_config()
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "project_name": cfg["project"]["name"],
            "disclaimer": cfg["ui"]["disclaimer"],
            "source_name": cfg["data"]["source"]["name"],
            "source_url": cfg["data"]["source"]["url"],
        },
    )
