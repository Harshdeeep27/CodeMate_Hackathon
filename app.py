import logging
import os
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from terminal_backend import TerminalBackend

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI()
backend = TerminalBackend("sandbox")

# Enable CORS for frontend requests
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve static files
app.mount("/static", StaticFiles(directory="static", html=True), name="static")

@app.post("/run")
async def run_command(req: Request):
    data = await req.json()
    cmd = data.get("command", "")
    logger.info(f"Received command: {cmd}")
    res = backend.parse_and_run(cmd)
    logger.info(f"Result: {res}")
    return JSONResponse(res)

@app.get("/")
async def root():
    index_path = os.path.join("static", "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return JSONResponse({"message": "index.html not found in /static"})
