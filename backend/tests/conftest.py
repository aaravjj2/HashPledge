"""Pytest configuration and shared fixtures for HashPledge tests.

This conftest provides session-scoped fixtures to ensure integration tests
can always run against a Dockerized bitcoind (regtest) without skips.
"""

import os
import pytest
from app.bitcoin.rpc import BitcoinRPC


@pytest.fixture(scope="session")
def rpc():
    """
    Session-scoped Bitcoin RPC client using environment variables.
    
    The harness script (scripts/ci/with_test_bitcoind.sh) exports:
    - BITCOIND_RPC_URL
    - BITCOIND_RPC_USER
    - BITCOIND_RPC_PASS
    - BITCOIND_RPC_PORT
    
    This fixture reads those variables and provides a configured RPC client.
    """
    # Environment variables should be set by with_test_bitcoind.sh
    rpc_host = os.getenv("BITCOIND_RPC_HOST", "127.0.0.1")
    rpc_port = int(os.getenv("BITCOIND_RPC_PORT", "28443"))
    rpc_user = os.getenv("BITCOIND_RPC_USER", "testuser")
    rpc_pass = os.getenv("BITCOIND_RPC_PASS", "testpass")
    
    # Override settings for this session
    os.environ["BITCOIN_RPC_HOST"] = rpc_host
    os.environ["BITCOIN_RPC_PORT"] = str(rpc_port)
    os.environ["BITCOIN_RPC_USER"] = rpc_user
    os.environ["BITCOIN_RPC_PASSWORD"] = rpc_pass
    
    return BitcoinRPC()


@pytest.fixture(scope="session")
def ensure_wallet_and_funds(rpc):
    """
    Session-scoped fixture to initialize regtest state.
    
    Ensures:
    1. Test wallet exists (creates/loads hashpledge wallet)
    2. Wallet has spendable funds (mines 101 blocks for coinbase maturity)
    3. Returns wallet-specific RPC client ready for integration tests
    
    This makes integration tests deterministic and idempotent.
    """
    # Use same wallet name as production code
    wallet_name = "hashpledge"
    
    # Try to load wallet, create if it doesn't exist (use blockchain RPC)
    try:
        rpc.call("loadwallet", [wallet_name])
        print(f"✓ Loaded existing wallet: {wallet_name}")
    except Exception:
        # Wallet doesn't exist, create it
        try:
            rpc.call("createwallet", [wallet_name, False, False, "", False, True, False])
            print(f"✓ Created new wallet: {wallet_name}")
        except Exception as e:
            # Wallet might already be loaded
            print(f"⚠️  Wallet creation/load failed (may already exist): {e}")
    
    # Create wallet-specific RPC client
    wallet_rpc = BitcoinRPC(wallet_name=wallet_name)
    
    # Check current block count and balance
    block_count = rpc.call("getblockcount", [])
    balance = wallet_rpc.call("getbalance", [])
    print(f"  Current block height: {block_count}")
    print(f"  ✓ Wallet balance: {balance} BTC")
    
    # Mine blocks if needed (either chain is short OR wallet has no funds)
    needs_mining = block_count < 101 or balance == 0
    if needs_mining:
        blocks_needed = max(101 - block_count, 101)  # Mine at least 101 blocks for coinbase maturity
        print(f"  Mining {blocks_needed} blocks for coinbase maturity...")
        
        # Get a new address for mining rewards (requires wallet RPC)
        address = wallet_rpc.call("getnewaddress", ["mining", "bech32"])
        
        # Mine blocks to this address (blockchain RPC)
        rpc.call("generatetoaddress", [blocks_needed, address])
        
        new_height = rpc.call("getblockcount", [])
        new_balance = wallet_rpc.call("getbalance", [])
        print(f"  ✓ Mined to height {new_height}, balance: {new_balance} BTC")
    
    return wallet_rpc


@pytest.fixture(scope="function")
def funded_rpc(ensure_wallet_and_funds):
    """
    Function-scoped fixture that provides a funded RPC client.
    
    Each test gets a fresh reference to the session-level funded RPC.
    This allows tests to use the wallet without polluting each other.
    """
    return ensure_wallet_and_funds
