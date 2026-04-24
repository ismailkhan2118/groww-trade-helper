import os
from contextlib import asynccontextmanager
from typing import Optional

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from growwapi import GrowwAPI
from growwapi.groww.exceptions import (
    BaseGrowwException,
    GrowwAPIAuthenticationException,
    GrowwAPIAuthorisationException,
    GrowwAPIBadRequestException,
    GrowwAPINotFoundException,
    GrowwAPIRateLimitException,
    GrowwAPITimeoutException,
    InstrumentNotFoundException,
)
from pydantic import BaseModel

load_dotenv()

# ---------------------------------------------------------------------------
# Groww client — initialised once at startup
# ---------------------------------------------------------------------------

_groww: Optional[GrowwAPI] = None


def get_client() -> GrowwAPI:
    if _groww is None:
        raise HTTPException(status_code=503, detail="Groww client not initialised")
    return _groww


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _groww
    api_key = os.environ["GROWW_API_KEY"]
    secret = os.environ["GROWW_SECRET"]
    token = GrowwAPI.get_access_token(api_key=api_key, secret=secret)
    _groww = GrowwAPI(token)
    yield
    _groww = None


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(title="portiq-groww-helper", lifespan=lifespan)


# ---------------------------------------------------------------------------
# Groww exception → HTTP status mapping
# ---------------------------------------------------------------------------


def _groww_error(status: int, exc: BaseGrowwException) -> JSONResponse:
    body = {"error": exc.msg}
    if hasattr(exc, "code"):
        body["code"] = exc.code
    return JSONResponse(status_code=status, content=body)


@app.exception_handler(GrowwAPIAuthenticationException)
async def handle_auth(_: Request, exc: GrowwAPIAuthenticationException):
    return _groww_error(401, exc)


@app.exception_handler(GrowwAPIAuthorisationException)
async def handle_authz(_: Request, exc: GrowwAPIAuthorisationException):
    return _groww_error(403, exc)


@app.exception_handler(GrowwAPIBadRequestException)
async def handle_bad_request(_: Request, exc: GrowwAPIBadRequestException):
    return _groww_error(400, exc)


@app.exception_handler(GrowwAPINotFoundException)
async def handle_not_found(_: Request, exc: GrowwAPINotFoundException):
    return _groww_error(404, exc)


@app.exception_handler(GrowwAPIRateLimitException)
async def handle_rate_limit(_: Request, exc: GrowwAPIRateLimitException):
    return _groww_error(429, exc)


@app.exception_handler(GrowwAPITimeoutException)
async def handle_timeout(_: Request, exc: GrowwAPITimeoutException):
    return _groww_error(504, exc)


@app.exception_handler(InstrumentNotFoundException)
async def handle_instrument_not_found(_: Request, exc: InstrumentNotFoundException):
    return _groww_error(404, exc)


@app.exception_handler(BaseGrowwException)
async def handle_groww_base(_: Request, exc: BaseGrowwException):
    # Catch-all for any other SDK error
    return _groww_error(502, exc)


_APP_API_KEY = os.getenv("APP_API_KEY", "")


def verify_key(x_api_key: str = Header(...)):
    if not _APP_API_KEY or x_api_key != _APP_API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API key")


# ---------------------------------------------------------------------------
# Request models
# ---------------------------------------------------------------------------


class PlaceOrderRequest(BaseModel):
    trading_symbol: str
    quantity: int
    validity: str           # e.g. "DAY", "IOC"
    exchange: str           # e.g. "NSE", "BSE"
    segment: str            # e.g. "CASH", "FNO"
    product: str            # e.g. "CNC", "MIS"
    order_type: str         # e.g. "MARKET", "LIMIT"
    transaction_type: str   # e.g. "BUY", "SELL"
    price: Optional[float] = None
    trigger_price: Optional[float] = None
    order_reference_id: Optional[str] = None


# ---------------------------------------------------------------------------
# Orders
# ---------------------------------------------------------------------------


@app.post("/orders", dependencies=[Depends(verify_key)])
def place_order(body: PlaceOrderRequest, client: GrowwAPI = Depends(get_client)):
    result = client.place_order(
        trading_symbol=body.trading_symbol,
        quantity=body.quantity,
        validity=body.validity,
        exchange=body.exchange,
        segment=body.segment,
        product=body.product,
        order_type=body.order_type,
        transaction_type=body.transaction_type,
        price=body.price,
        trigger_price=body.trigger_price,
        order_reference_id=body.order_reference_id,
    )
    return result


@app.delete("/orders/{groww_order_id}", dependencies=[Depends(verify_key)])
def cancel_order(
    groww_order_id: str,
    segment: str = Query(..., description="Trading segment, e.g. CASH or FNO"),
    client: GrowwAPI = Depends(get_client),
):
    result = client.cancel_order(segment=segment, groww_order_id=groww_order_id)
    return result


@app.get("/orders/{groww_order_id}", dependencies=[Depends(verify_key)])
def get_order_detail(
    groww_order_id: str,
    segment: str = Query(..., description="Trading segment, e.g. CASH or FNO"),
    client: GrowwAPI = Depends(get_client),
):
    result = client.get_order_detail(groww_order_id=groww_order_id, segment=segment)
    return result


@app.get("/orders", dependencies=[Depends(verify_key)])
def get_order_list(
    segment: Optional[str] = Query(None, description="CASH, FNO, or omit for both"),
    page: Optional[int] = Query(None, ge=0),
    page_size: Optional[int] = Query(None, ge=1, le=100),
    client: GrowwAPI = Depends(get_client),
):
    result = client.get_order_list(segment=segment, page=page, page_size=page_size)
    return result


# ---------------------------------------------------------------------------
# Portfolio
# ---------------------------------------------------------------------------


@app.get("/portfolio/holdings", dependencies=[Depends(verify_key)])
def get_holdings(client: GrowwAPI = Depends(get_client)):
    result = client.get_holdings_for_user()
    return result


# ---------------------------------------------------------------------------
# Live data
# ---------------------------------------------------------------------------


@app.get("/ltp", dependencies=[Depends(verify_key)])
def get_ltp(
    segment: str = Query(..., description="Trading segment, e.g. CASH"),
    symbols: str = Query(
        ...,
        description="Comma-separated exchange-prefixed symbols, e.g. NSE_RELIANCE,NSE_INFY (max 50)",
    ),
    client: GrowwAPI = Depends(get_client),
):
    symbol_list = [s.strip() for s in symbols.split(",") if s.strip()]
    if len(symbol_list) > 50:
        raise HTTPException(status_code=400, detail="Maximum 50 symbols per request")
    exchange_trading_symbols = symbol_list[0] if len(symbol_list) == 1 else tuple(symbol_list)
    result = client.get_ltp(segment=segment, exchange_trading_symbols=exchange_trading_symbols)
    return result


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------


@app.get("/health")
def health():
    return {"status": "ok"}
