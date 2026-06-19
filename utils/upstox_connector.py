"""
Upstox Broker Connector — Lightweight REST wrapper for Upstox API v2.
Supports OAuth authorization, profile loading, holdings fetching, and order placement.
Provides an automated sandbox/mock mode if API keys are missing.
"""
import os
import requests
from dotenv import load_dotenv

load_dotenv()

UPSTOX_API_KEY = os.getenv("UPSTOX_API_KEY", "")
UPSTOX_API_SECRET = os.getenv("UPSTOX_API_SECRET", "")
UPSTOX_REDIRECT_URI = os.getenv("UPSTOX_REDIRECT_URI", "http://localhost:8501")


def is_sandbox_mode() -> bool:
    """Check if we are in sandbox/mock mode (keys not set)."""
    return not UPSTOX_API_KEY or "your_upstox" in UPSTOX_API_KEY


def get_login_url() -> str:
    """Generate the OAuth login dialog URL for Upstox."""
    if is_sandbox_mode():
        return "#mock-login"
    return f"https://api.upstox.com/v2/login/authorization/dialog?client_id={UPSTOX_API_KEY}&redirect_uri={UPSTOX_REDIRECT_URI}&response_type=code"


def generate_access_token(code: str) -> dict:
    """Exchange OAuth authorization code for Upstox Access Token."""
    if is_sandbox_mode() or code == "sandbox_code":
        return {
            "success": True,
            "access_token": "sandbox_access_token_12345",
            "user_name": "Sandbox Trader (Mock Mode)",
            "message": "Connected in sandbox/mock mode"
        }

    url = "https://api.upstox.com/v2/login/authorization/token"
    headers = {
        "accept": "application/json",
        "Content-Type": "application/x-www-form-urlencoded"
    }
    data = {
        "code": code,
        "client_id": UPSTOX_API_KEY,
        "client_secret": UPSTOX_API_SECRET,
        "redirect_uri": UPSTOX_REDIRECT_URI,
        "grant_type": "authorization_code"
    }

    try:
        resp = requests.post(url, headers=headers, data=data, timeout=10)
        if resp.status_code == 200:
            res_data = resp.json()
            return {
                "success": True,
                "access_token": res_data.get("access_token"),
                "user_name": res_data.get("user_name", "Upstox User"),
                "message": "Authentication successful"
            }
        else:
            return {
                "success": False,
                "message": f"Failed token exchange: {resp.text}"
            }
    except Exception as e:
        return {
            "success": False,
            "message": f"Network error during authentication: {str(e)}"
        }


def get_user_profile(token: str) -> dict:
    """Fetch Upstox user profile details."""
    if token == "sandbox_access_token_12345":
        return {
            "status": "success",
            "data": {
                "user_name": "Sandbox Trader",
                "email": "sandbox@bharatinteledg.com",
                "broker": "UPSTOX MOCK",
                "exchanges": ["NSE", "BSE", "MCX"]
            }
        }

    url = "https://api.upstox.com/v2/user/profile"
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}

    try:
        resp = requests.get(url, headers=headers, timeout=10)
        if resp.status_code == 200:
            return resp.json()
    except Exception:
        pass
    return {"status": "error", "message": "Failed to fetch profile"}


def get_upstox_holdings(token: str) -> list:
    """Fetch user's holdings."""
    if token == "sandbox_access_token_12345":
        return [
            {"tradingsymbol": "HAL", "quantity": 15, "average_price": 3120.50, "last_price": 3280.0, "pnl": 2392.50},
            {"tradingsymbol": "BEL", "quantity": 120, "average_price": 185.20, "last_price": 204.10, "pnl": 2268.0},
            {"tradingsymbol": "DIXON", "quantity": 5, "average_price": 6450.0, "last_price": 6210.0, "pnl": -1200.0},
        ]

    url = "https://api.upstox.com/v2/portfolio/long-term-holdings"
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}

    try:
        resp = requests.get(url, headers=headers, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            return data.get("data", [])
    except Exception:
        pass
    return []


def place_upstox_order(
    token: str,
    ticker: str,
    action: str,
    quantity: int,
    price: float = 0.0,
    order_type: str = "MARKET",
    trigger_price: float = 0.0,
    stop_loss: float = 0.0,
    target: float = 0.0
) -> dict:
    """
    Place an order via Upstox API v2.
    - ticker: standard code (e.g. HAL.NS or HAL)
    - action: BUY or SELL
    - order_type: LIMIT, MARKET, SL, SL-M
    - stop_loss: Stop-loss price trigger
    - target: Take-profit target price trigger
    """
    # Clean ticker to upstox symbol (HAL.NS -> HAL)
    clean_sym = ticker.upper().replace(".NS", "").replace(".BO", "")
    instrument_key = f"NSE_EQ|{clean_sym}"

    if token == "sandbox_access_token_12345":
        target_msg = f" | Target: {target}" if target > 0 else ""
        sl_msg = f" | Stop Loss: {stop_loss}" if stop_loss > 0 else ""
        return {
            "status": "success",
            "message": f"Bracket Order simulated successfully in Sandbox Mode{target_msg}{sl_msg}",
            "data": {
                "order_id": "MOCK-178155-9082",
                "symbol": clean_sym,
                "action": action,
                "quantity": quantity,
                "price": price if order_type == "LIMIT" else "Market price",
                "order_type": order_type,
                "stop_loss": stop_loss,
                "target": target
            }
        }

    # If stop_loss or target are specified, we try placing a GTT (Good Till Triggered) order
    if stop_loss > 0.0 or target > 0.0:
        url = "https://api.upstox.com/v2/gtt/place"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json"
        }
        
        # Upstox GTT Bracket order payload structure
        rules = []
        if stop_loss > 0.0:
            rules.append({
                "type": "STOP_LOSS",
                "trigger_price": float(stop_loss),
                "transaction_type": "SELL" if action == "BUY" else "BUY"
            })
        if target > 0.0:
            rules.append({
                "type": "TARGET",
                "trigger_price": float(target),
                "transaction_type": "SELL" if action == "BUY" else "BUY"
            })

        payload = {
            "quantity": int(quantity),
            "product": "D",  # Delivery GTT
            "validity": "GTT",
            "price": float(price) if price > 0 else 0.0,
            "instrument_token": instrument_key,
            "transaction_type": action,
            "rules": rules
        }
        
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=10)
            res_data = resp.json()
            if resp.status_code == 200 and res_data.get("status") == "success":
                return {
                    "status": "success",
                    "message": f"Bracket GTT Order placed: GTT ID {res_data.get('data', {}).get('gtt_id')}",
                    "data": res_data.get("data")
                }
            # If GTT endpoint fails, fall back to a standard order and log warning
            fallback_res = place_upstox_order(token, ticker, action, quantity, price, order_type, trigger_price)
            if fallback_res["status"] == "success":
                fallback_res["message"] = f"⚠️ Bracket placement failed ({res_data.get('errors', [{}])[0].get('message', 'GTT unsupported')}). Standard order executed: {fallback_res['message']}"
            return fallback_res
        except Exception:
            # Fall back to standard order
            return place_upstox_order(token, ticker, action, quantity, price, order_type, trigger_price)

    url = "https://api.upstox.com/v2/order/place"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json"
    }

    # Upstox order payload parameters
    payload = {
        "quantity": int(quantity),
        "product": "D",  # D = Delivery (CNC), I = Intraday (MIS)
        "validity": "DAY",
        "price": float(price) if order_type == "LIMIT" else 0.0,
        "tag": "bharat-intel-os",
        "instrument_token": instrument_key,
        "order_type": order_type,
        "transaction_type": action,
        "disclosed_quantity": 0,
        "trigger_price": float(trigger_price) if "SL" in order_type else 0.0,
        "is_amo": False
    }

    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=10)
        res_data = resp.json()
        if resp.status_code == 200 and res_data.get("status") == "success":
            return {
                "status": "success",
                "message": f"Order placed successfully: Order ID {res_data.get('data', {}).get('order_id')}",
                "data": res_data.get("data")
            }
        else:
            return {
                "status": "error",
                "message": res_data.get("errors", [{}])[0].get("message", f"Upstox API Error: {resp.text}")
            }
    except Exception as e:
        return {
            "status": "error",
            "message": f"Order placement failed due to network error: {str(e)}"
        }
