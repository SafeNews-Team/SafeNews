"""Serve the compiled SafeNews UI and its authenticated API at the same origin."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
from urllib.parse import urlsplit
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from .live import VERSION,feed,log
from fastapi import Depends, HTTPException, Response
from .api import app, Preferences
from .auth import require_user
from .api_clients import get_read_client

@app.post("/api/feed")
def read_feed(preferences: Preferences, response: Response, user_id: str = Depends(require_user)):
    response.headers["Cache-Control"] = "private, no-store"
    cutoff = (datetime.now(timezone.utc) - timedelta(days=3)).isoformat()
    try:
        rows = (get_read_client().table("articles")
                .select("id,title,original_text,source_name,source_url,created_at,published_at,analysis,analysis_version,attribution,processing_allowed,content_type")
                .eq("analysis_version", VERSION).or_(f"created_at.gte.{cutoff},source_name.eq.SafeNews")
                .order("created_at", desc=True).limit(40).execute().data)
        return {"items": feed(rows, preferences.model_dump()), "levels": preferences.model_dump()}
    except Exception as error:
        log.error("Feed failed: %s", type(error).__name__)
        raise HTTPException(503, "Feed unavailable") from None


dist=Path(__file__).resolve().parents[1]/'frontend'/'dist'
hosts={'Ynet':'ynet.co.il','Walla News':'walla.co.il','Mako / N12':'mako.co.il'}

@app.get('/api/links')
def read_links(user_id:str=Depends(require_user)):
    cutoff=(datetime.now(timezone.utc)-timedelta(days=2)).isoformat()
    rows=(get_read_client().table('articles').select('source_name,source_url,published_at')
          .gte('published_at',cutoff).order('published_at',desc=True).limit(90).execute().data)
    links={}
    for row in rows:
        name=row['source_name']
        if name in links or name not in hosts: continue
        try: url=urlsplit(row['source_url'] or '')
        except ValueError: continue
        h=url.hostname or ''
        if url.scheme=='https' and (h==hosts[name] or h.endswith('.'+hosts[name])):
            links[name]=dict(name=name,url=row['source_url'],date=row['published_at'])
    return list(links.values())

@app.get('/healthz')
def healthz():
    return {'ok':True}

@app.middleware('http')
async def guard(request,call_next):
    path=request.url.path
    if path.startswith(('/docs','/redoc','/openapi','/api/dev','/api/health')): return Response(status_code=404)
    if path in ('/','/auth/confirm','/auth/confirm/'): res=FileResponse(dist/'index.html')
    else: res=await call_next(request)
    res.headers['Cache-Control']='private, no-store'
    res.headers['Referrer-Policy']='no-referrer'
    res.headers['X-Frame-Options']='DENY'
    res.headers['X-Content-Type-Options']='nosniff'
    return res
app.mount('/',StaticFiles(directory=dist),name='static')
