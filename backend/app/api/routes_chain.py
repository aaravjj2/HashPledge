"""Chain status and mining API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.bitcoin.rpc import BitcoinRPCError, get_rpc
from app.bitcoin.wallet import get_wallet
from app.core.config import get_settings
from app.core.logging import get_logger
from app.db.session import get_db

logger = get_logger("api.routes_chain")
router = APIRouter(prefix="/api/chain", tags=["chain"])


class MineRequest(BaseModel):
    blocks: int = Field(ge=1, le=200, default=1)


@router.get("/status")
def chain_status():
    """Get current chain status: height, bestblockhash, mempool, balance."""
    try:
        wallet = get_wallet()
        return wallet.get_chain_status()
    except Exception as e:
        raise HTTPException(status_code=503, detail={"code": "RPC_ERROR", "message": str(e)})


@router.post("/mine")
def mine_blocks(req: MineRequest):
    """Mine N blocks to the backend mining address."""
    try:
        wallet = get_wallet()
        block_hashes = wallet.mine_blocks(req.blocks)
        status = wallet.get_chain_status()
        return {
            "mined_blocks": len(block_hashes),
            "block_hashes": block_hashes,
            "new_height": status["height"],
            "bestblockhash": status["bestblockhash"],
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail={"code": "MINING_ERROR", "message": str(e)})


# MILESTONE 2: Reorg simulation endpoints (DEMO only)

class InvalidateRequest(BaseModel):
    block_hash: str


class ReconsiderRequest(BaseModel):
    block_hash: str


@router.post("/invalidate")
def invalidate_block(req: InvalidateRequest, db: Session = Depends(get_db)):
    """
    Invalidate a block (DEMO only, feature-flagged).
    
    Calls Bitcoin Core's invalidateblock RPC.
    This marks the block and all descendants as invalid, causing a reorg.
    """
    settings = get_settings()
    if not settings.enable_reorg_detection:
        raise HTTPException(status_code=403, detail={"code": "FEATURE_DISABLED", "message": "Reorg simulation disabled"})
    
    rpc = get_rpc()
    try:
        rpc.call("invalidateblock", [req.block_hash])
        logger.info(f"Invalidated block: {req.block_hash}")
        
        # Get new chain tip
        new_height = rpc.getblockcount()
        new_tip = rpc.getbestblockhash()
        
        return {
            "success": True,
            "invalidated_block": req.block_hash,
            "new_height": new_height,
            "new_tip": new_tip,
        }
    except BitcoinRPCError as e:
        logger.error(f"Failed to invalidate block: {e}")
        raise HTTPException(status_code=500, detail={"code": "RPC_ERROR", "message": f"RPC error: {e.message}"})


@router.post("/reconsider")
def reconsider_block(req: ReconsiderRequest, db: Session = Depends(get_db)):
    """
    Reconsider a previously invalidated block (DEMO only).
    
    Calls Bitcoin Core's reconsiderblock RPC.
    """
    settings = get_settings()
    if not settings.enable_reorg_detection:
        raise HTTPException(status_code=403, detail={"code": "FEATURE_DISABLED", "message": "Reorg simulation disabled"})
    
    rpc = get_rpc()
    try:
        rpc.call("reconsiderblock", [req.block_hash])
        logger.info(f"Reconsidered block: {req.block_hash}")
        
        new_height = rpc.getblockcount()
        new_tip = rpc.getbestblockhash()
        
        return {
            "success": True,
            "reconsidered_block": req.block_hash,
            "new_height": new_height,
            "new_tip": new_tip,
        }
    except BitcoinRPCError as e:
        logger.error(f"Failed to reconsider block: {e}")
        raise HTTPException(status_code=500, detail={"code": "RPC_ERROR", "message": f"RPC error: {e.message}"})


@router.post("/reorg_demo")
def reorg_demo(db: Session = Depends(get_db)):
    """
    One-click reorg simulation (DEMO only).
    
    1. Mines 2 blocks
    2. Invalidates the first mined block (causing chain to revert)
    3. Returns before/after state
    """
    settings = get_settings()
    if not settings.enable_reorg_detection:
        raise HTTPException(status_code=403, detail={"code": "FEATURE_DISABLED", "message": "Reorg simulation disabled"})
    
    rpc = get_rpc()
    
    try:
        # Get initial state
        initial_height = rpc.getblockcount()
        initial_tip = rpc.getbestblockhash()
        
        # Mine 2 blocks
        address = rpc.call("getnewaddress", ["", "bech32"])
        block_hashes = rpc.call("generatetoaddress", [2, address])
        
        after_mine_height = rpc.getblockcount()
        after_mine_tip = rpc.getbestblockhash()
        
        # Invalidate the first mined block
        target_block = block_hashes[0]
        rpc.call("invalidateblock", [target_block])
        
        after_reorg_height = rpc.getblockcount()
        after_reorg_tip = rpc.getbestblockhash()
        
        logger.info(f"Reorg demo: invalidated {target_block}, height {after_mine_height} → {after_reorg_height}")
        
        return {
            "success": True,
            "initial": {
                "height": initial_height,
                "tip": initial_tip,
            },
            "after_mine": {
                "height": after_mine_height,
                "tip": after_mine_tip,
                "mined_blocks": block_hashes,
            },
            "after_reorg": {
                "height": after_reorg_height,
                "tip": after_reorg_tip,
                "invalidated_block": target_block,
            },
        }
    except BitcoinRPCError as e:
        logger.error(f"Reorg demo failed: {e}")
        raise HTTPException(status_code=500, detail={"code": "RPC_ERROR", "message": f"RPC error: {e.message}"})
