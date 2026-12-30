"""FastAPI application factory, HTTP API and static UI."""
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from backend.database import Database, default_db_path
from backend.inference import ModelService
from backend.models import TransactionRequest,ReviewRequest,FreezeRequest,ResetRequest
from backend.services.banking import BankingService,DomainError

ROOT=Path(__file__).resolve().parents[1]

def create_app(db_path=None):
    app=FastAPI(title="CEDRA Banking Sandbox API",version="1.0.0",description="Fictional demo ledger with server-side AI risk screening. Not a real bank.")
    service=BankingService(Database(db_path or default_db_path()),ModelService())
    app.state.banking=service

    @app.exception_handler(DomainError)
    async def domain_error(_:Request,exc:DomainError):
        return JSONResponse(status_code=exc.status,content={"detail":exc.message})

    @app.get("/api/health")
    def health():return {"status":"ok","mode":"simulation","model":service.models.fraud["version"]}

    @app.get("/api/state")
    def state():return service.snapshot()

    @app.get("/api/models")
    def models():return service.models.public_metadata()

    @app.get("/api/audit")
    def audit():return service.audit()

    @app.post("/api/transactions",status_code=201)
    def transaction(request:TransactionRequest):return service.submit(request)

    @app.post("/api/transactions/{transaction_id}/review")
    def review(transaction_id:str,request:ReviewRequest):return service.review(transaction_id,request.decision)

    @app.post("/api/card/freeze")
    def freeze(request:FreezeRequest):return service.freeze(request.frozen)

    @app.post("/api/reset")
    def reset(_:ResetRequest):return service.reset()

    app.mount("/assets",StaticFiles(directory=ROOT/"frontend"),name="assets")

    @app.get("/",include_in_schema=False)
    def home():return FileResponse(ROOT/"frontend"/"index.html")
    return app

app=create_app()
