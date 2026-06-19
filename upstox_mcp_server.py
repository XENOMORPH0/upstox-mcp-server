"""
Upstox MCP Server — Exposes Upstox brokerage tools (holdings, profile, order execution)
to Claude Desktop, Cursor, or other LLM agents using Anthropic's Model Context Protocol (MCP).
Runs as a standard stdin/stdout JSON-RPC server.
"""
import sys
import json
import os
from dotenv import load_dotenv

# Add project root to path to import upstox_connector
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from utils.upstox_connector import get_upstox_holdings, place_upstox_order, get_user_profile

load_dotenv()

# We look for a token stored in .env or session configuration
UPSTOX_ACCESS_TOKEN = os.getenv("UPSTOX_ACCESS_TOKEN", "sandbox_access_token_12345")


def list_tools():
    """Return the list of tools available through this MCP server."""
    return {
        "tools": [
            {
                "name": "get_profile",
                "description": "Fetch user profile details from the connected Upstox account.",
                "inputSchema": {
                    "type": "object",
                    "properties": {}
                }
            },
            {
                "name": "get_holdings",
                "description": "Fetch current portfolio long-term holdings and PnL metrics.",
                "inputSchema": {
                    "type": "object",
                    "properties": {}
                }
            },
            {
                "name": "place_order",
                "description": "Place a BUY or SELL order directly on the NSE/BSE stock exchange via Upstox.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "ticker": {
                            "type": "string",
                            "description": "Ticker symbol (e.g. TATAMOTORS, HAL, SBIN)"
                        },
                        "action": {
                            "type": "string",
                            "enum": ["BUY", "SELL"],
                            "description": "Order transaction type (BUY or SELL)"
                        },
                        "quantity": {
                            "type": "integer",
                            "description": "Number of shares to trade"
                        },
                        "price": {
                            "type": "number",
                            "description": "Limit price for LIMIT orders (optional, default is 0.0 for MARKET)"
                        },
                        "order_type": {
                            "type": "string",
                            "enum": ["MARKET", "LIMIT"],
                            "description": "Order type parameter (MARKET or LIMIT)"
                        },
                        "stop_loss": {
                            "type": "number",
                            "description": "Optional Stop-loss trigger price (GTT leg)"
                        },
                        "target": {
                            "type": "number",
                            "description": "Optional Profit target price (GTT leg)"
                        }
                    },
                    "required": ["ticker", "action", "quantity"]
                }
            }
        ]
    }


def call_tool(name, arguments):
    """Execute a specific tool and return the output payload."""
    token = UPSTOX_ACCESS_TOKEN
    
    if name == "get_profile":
        profile = get_user_profile(token)
        return {
            "content": [
                {
                    "type": "text",
                    "text": json.dumps(profile, indent=2)
                }
            ]
        }
        
    elif name == "get_holdings":
        holdings = get_upstox_holdings(token)
        return {
            "content": [
                {
                    "type": "text",
                    "text": json.dumps(holdings, indent=2)
                }
            ]
        }
        
    elif name == "place_order":
        ticker = arguments.get("ticker")
        action = arguments.get("action")
        quantity = arguments.get("quantity")
        price = arguments.get("price", 0.0)
        order_type = arguments.get("order_type", "MARKET")
        stop_loss = arguments.get("stop_loss", 0.0)
        target = arguments.get("target", 0.0)
        
        res = place_upstox_order(
            token=token,
            ticker=ticker,
            action=action,
            quantity=quantity,
            price=price,
            order_type=order_type,
            stop_loss=stop_loss,
            target=target
        )
        return {
            "content": [
                {
                    "type": "text",
                    "text": json.dumps(res, indent=2)
                }
            ]
        }
        
    else:
        raise ValueError(f"Unknown tool: {name}")


def main():
    """Main JSON-RPC input processing loop."""
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            request = json.loads(line)
            req_id = request.get("id")
            method = request.get("method")
            
            if method == "tools/list":
                result = list_tools()
                response = {
                    "jsonrpc": "2.0",
                    "result": result,
                    "id": req_id
                }
            elif method == "tools/call":
                params = request.get("params", {})
                name = params.get("name")
                arguments = params.get("arguments", {})
                result = call_tool(name, arguments)
                response = {
                    "jsonrpc": "2.0",
                    "result": result,
                    "id": req_id
                }
            else:
                response = {
                    "jsonrpc": "2.0",
                    "error": {
                        "code": -32601,
                        "message": f"Method not found: {method}"
                    },
                    "id": req_id
                }
            sys.stdout.write(json.dumps(response) + "\n")
            sys.stdout.flush()
        except Exception as e:
            err_response = {
                "jsonrpc": "2.0",
                "error": {
                    "code": -32603,
                    "message": f"Internal error: {str(e)}"
                },
                "id": None
            }
            sys.stdout.write(json.dumps(err_response) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
