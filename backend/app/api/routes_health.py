"""Health check endpoint for E2E readiness."""

from fastapi import APIRouter
from app.core.config import get_settings
from app.bitcoin.rpc import BitcoinRPC
import os

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
def health_check():
    """
    Health check endpoint for E2E stack readiness.
    
    Returns service status, RPC connectivity, and deterministic mode info.
    """
    settings = get_settings()
    
    # Check RPC connectivity
    rpc_connected = False
    wallet_ready = False
    try:
        client = BitcoinRPC()
        client.call("getblockchaininfo")
        rpc_connected = True
        # Check if wallet is loaded
        try:
            wallet_client = BitcoinRPC(wallet_name="hashpledge")
            wallet_client.call("getbalance")
            wallet_ready = True
        except Exception:
            pass
    except Exception:
        pass
    
    return {
        "status": "ok",
        "rpc_connected": rpc_connected,
        "wallet_ready": wallet_ready,
        "db_path": os.getenv("DB_PATH", "hashpledge.db"),
        "fixed_now_unix": settings.fixed_now_unix,
        "demo_mode": os.getenv("DEMO_MODE", "0") == "1",
        "seed": os.getenv("SEED", "unset"),
    }
