from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.encoders import jsonable_encoder

from app.api.routes import auth, cart, genie, orders, restaurants
from app.services.commerce import CommerceError

app = FastAPI(title="Twiggy Commerce API", version="0.1.0")


@app.exception_handler(CommerceError)
async def commerce_error_handler(request: Request, exc: CommerceError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"error": {"code": exc.code, "message": exc.message, "details": exc.details}})


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(status_code=422, content=jsonable_encoder({"error": {"code": "VALIDATION_ERROR", "message": "Request validation failed.", "details": exc.errors()}}))


@app.exception_handler(HTTPException)
async def http_error_handler(request: Request, exc: HTTPException) -> JSONResponse:
    detail = exc.detail if isinstance(exc.detail, dict) else {"code": "HTTP_ERROR", "message": str(exc.detail)}
    code = detail.get("code", "HTTP_ERROR")
    message = detail.get("message", "Request failed.")
    details = detail.get("details", {key: value for key, value in detail.items() if key not in {"code", "message"}})
    return JSONResponse(status_code=exc.status_code, content=jsonable_encoder({"error": {"code": code, "message": message, "details": details}}), headers=exc.headers)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


for route in (auth.router, restaurants.router, cart.router, orders.router, genie.router):
    app.include_router(route, prefix="/api")
