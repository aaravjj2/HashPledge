"""HashPledge — PoW-aligned Bitcoin preconfirmation receipts.

FastAPI application entry point.
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes_chain import router as chain_router
from app.api.routes_health import router as health_router
from app.api.routes_intents import router as intents_router
from app.api.routes_miners import router as miners_router
from app.api.routes_preconfirm import router as preconfirm_router
from app.api.routes_verify import router as verify_router
from app.bitcoin.rpc import wait_for_rpc
from app.bitcoin.wallet import WalletManager
from app.core.logging import get_logger, setup_logging
from app.db.session import init_db

logger = get_logger("main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown."""
    setup_logging()
    logger.info("HashPledge starting...")

    # Initialize database
    init_db()
    logger.info("Database initialized")

    # Wait for Bitcoin Core RPC
    rpc = wait_for_rpc()

    # Initialize wallet
    wallet = WalletManager(rpc)
    mining_addr = wallet.initialize()

    logger.info("=" * 60)
    logger.info("  HashPledge Backend Ready")
    logger.info(f"  API:            http://0.0.0.0:8000")
    logger.info(f"  Docs:           http://0.0.0.0:8000/docs")
    logger.info(f"  Mining address: {mining_addr}")
    logger.info("=" * 60)

    yield

    logger.info("HashPledge shutting down")


app = FastAPI(
    title="HashPledge",
    description=(
        "PoW-aligned Bitcoin preconfirmation receipts with "
        "cryptographic commitments and economic bonding"
    ),
    version="0.1.0",
    lifespan=lifespan,
)

# CORS — allow frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "*",  # Allow all origins for simplicity (tighten in production)
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",  # E2E vite preview
        "http://127.0.0.1:4173",  # E2E vite preview
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(health_router)
app.include_router(chain_router)
app.include_router(intents_router)
app.include_router(preconfirm_router)
app.include_router(verify_router)
app.include_router(miners_router)
