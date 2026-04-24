# portiq-groww-helper

Lightweight REST API server that wraps the Groww Trade API Python SDK (`growwapi`).
Designed to be called as a tool by an external AI system.

## Purpose
Exposes Groww brokerage operations (orders, portfolio, live data) as REST endpoints
so other AI agents can call them via HTTP tool calls.

## Deployment
- Target: AWS EC2 (2 GiB RAM) — keep footprint minimal
- Server: `uvicorn main:app` (production: add `--workers 1 --limit-concurrency 20`)
- Port: 8000 (default)

## Stack
- `fastapi` — API framework (pulls starlette + pydantic, both required anyway)
- `uvicorn` — ASGI server, no extras needed
- `growwapi` — Groww Trade API SDK (`pip install growwapi`)
- `python-dotenv` — env var loading

## SDK Reference (growwapi)
Docs: https://groww.in/trade-api/docs/python-sdk

### Init
```python
from growwapi import GrowwAPI
access_token = GrowwAPI.get_access_token(api_key=..., secret=...)
groww = GrowwAPI(access_token)
```

### Methods used
| Method | Signature |
|--------|-----------|
| place_order | `(trading_symbol, quantity, validity, exchange, segment, product, order_type, transaction_type, price=None, trigger_price=None, order_reference_id=None)` |
| cancel_order | `(segment, groww_order_id)` |
| get_order_detail | `(groww_order_id, segment)` |
| get_order_list | `(segment=None, page=None, page_size=None)` — max page_size 100 |
| get_holdings_for_user | `(timeout=5)` |
| get_ltp | `(segment, exchange_trading_symbols)` — up to 50 symbols, pass tuple for multiple |

## Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/orders` | Place a new order |
| DELETE | `/orders/{groww_order_id}` | Cancel an order |
| GET | `/orders/{groww_order_id}` | Get order details |
| GET | `/orders` | List orders (paginated) |
| GET | `/portfolio/holdings` | Get current holdings |
| GET | `/ltp` | Get last traded price (up to 50 symbols) |

## Auth
All requests require `X-API-Key` header matching the `APP_API_KEY` env var.
This is the key for *this* server, not the Groww API key.

## Environment Variables
```
GROWW_API_KEY=       # Groww Trade API key
GROWW_SECRET=        # Groww Trade API secret
APP_API_KEY=         # Key required by callers of this server
```

## Run
```bash
pip install -r requirements.txt
cp .env.example .env  # fill in values
uvicorn main:app --host 0.0.0.0 --port 8000
```
