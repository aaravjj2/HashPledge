"""Integration tests — Bitcoin Core RPC (regtest) via Dockerized harness.

Constitutional compliance: Zero skipped tests.

These tests ALWAYS run because the CI harness (scripts/ci/with_test_bitcoind.sh)
ensures a Dockerized bitcoind is available. No environment gates, no skips.

Fixtures from conftest.py provide:
- rpc: Session-scoped RPC client
- ensure_wallet_and_funds: Session-scoped wallet initialization
- funded_rpc: Function-scoped funded RPC reference
"""

import pytest
from app.bitcoin.rpc import BitcoinRPC


class TestBitcoinRPCIntegration:
    def test_getblockchaininfo(self, funded_rpc):
        """Verify RPC connection and regtest chain."""
        rpc = funded_rpc
        info = rpc.call("getblockchaininfo", [])
        assert info["chain"] == "regtest"
        assert "blocks" in info
        assert info["blocks"] >= 101  # Matured coinbase

    def test_generate_and_check_height(self, funded_rpc):
        """Verify block generation works."""
        rpc = funded_rpc
        
        height_before = rpc.call("getblockcount", [])
        
        # Get address for mining
        address = rpc.call("getnewaddress", ["test", "bech32"])
        
        # Mine 1 block
        rpc.call("generatetoaddress", [1, address])
        
        height_after = rpc.call("getblockcount", [])
        assert height_after == height_before + 1

    def test_create_and_broadcast_tx(self, funded_rpc):
        """Verify transaction creation, signing, and broadcasting."""
        rpc = funded_rpc
        
        # Get a new address for the recipient
        recipient_addr = rpc.call("getnewaddress", ["test", "bech32"])
        
        # Create a funded transaction (10000 sats)
        # Use createrawtransaction + fundrawtransaction + signrawtransactionwithwallet
        
        # Simple approach: use sendtoaddress which handles everything
        txid = rpc.call("sendtoaddress", [recipient_addr, 0.0001, "", "", False])  # 10000 sats = 0.0001 BTC
        assert len(txid) == 64
        
        # Mine a block to confirm
        mine_addr = rpc.call("getnewaddress", ["mining", "bech32"])
        rpc.call("generatetoaddress", [1, mine_addr])
        
        # Verify transaction is confirmed
        tx_info = rpc.call("gettransaction", [txid])
        assert tx_info["confirmations"] >= 1
