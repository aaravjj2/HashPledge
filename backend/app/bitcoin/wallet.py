"""Bitcoin Core wallet management for HashPledge."""

from __future__ import annotations

from app.bitcoin.rpc import BitcoinRPC, BitcoinRPCError, get_rpc
from app.core.logging import get_logger

logger = get_logger("bitcoin.wallet")

WALLET_NAME = "hashpledge"
INITIAL_BLOCKS = 101  # Coinbase maturity


class WalletManager:
    """Manages the HashPledge wallet on regtest."""

    def __init__(self, rpc: BitcoinRPC | None = None):
        # Use wallet-specific RPC client after wallet is loaded
        self.rpc = rpc or get_rpc()
        self._wallet_rpc: BitcoinRPC | None = None
        self._mining_address: str | None = None

    def initialize(self) -> str:
        """Create/load wallet; mine initial blocks if needed. Returns mining address."""
        self._ensure_wallet()
        # Use wallet-specific RPC client for wallet commands
        self._wallet_rpc = BitcoinRPC(wallet_name=WALLET_NAME)
        self._mining_address = self._wallet_rpc.getnewaddress("mining", "bech32")

        # Mine initial blocks if chain is empty
        height = self.rpc.getblockcount()
        if height < INITIAL_BLOCKS:
            needed = INITIAL_BLOCKS - height
            logger.info(f"Mining {needed} initial blocks for coinbase maturity...")
            self.rpc.generatetoaddress(needed, self._mining_address)
            height = self.rpc.getblockcount()

        balance = self._wallet_rpc.getbalance()
        logger.info(
            f"Wallet ready: address={self._mining_address}, "
            f"height={height}, balance={balance:.8f} BTC"
        )
        return self._mining_address

    def _ensure_wallet(self) -> None:
        """Create wallet if it doesn't exist, load if unloaded."""
        wallets = self.rpc.listwallets()
        if WALLET_NAME in wallets:
            logger.info(f"Wallet '{WALLET_NAME}' already loaded")
            return

        try:
            self.rpc.createwallet(WALLET_NAME)
            logger.info(f"Created wallet '{WALLET_NAME}'")
        except BitcoinRPCError as e:
            if "already exists" in e.message.lower():
                try:
                    self.rpc.loadwallet(WALLET_NAME)
                    logger.info(f"Loaded existing wallet '{WALLET_NAME}'")
                except BitcoinRPCError:
                    logger.warning(f"Wallet '{WALLET_NAME}' already loaded (race condition)")
            else:
                raise

    @property
    def mining_address(self) -> str:
        if self._mining_address is None:
            wallet_rpc = self._wallet_rpc or BitcoinRPC(wallet_name=WALLET_NAME)
            self._mining_address = wallet_rpc.getnewaddress("mining", "bech32")
        return self._mining_address

    def get_chain_status(self) -> dict:
        """Get current chain status."""
        info = self.rpc.getblockchaininfo()
        mempool = self.rpc.getmempoolinfo()
        wallet_rpc = self._wallet_rpc or BitcoinRPC(wallet_name=WALLET_NAME)
        balance = wallet_rpc.getbalance()
        return {
            "height": info["blocks"],
            "bestblockhash": info["bestblockhash"],
            "chain": info["chain"],
            "mempool_size": mempool["size"],
            "wallet_balance_btc": balance,
            "wallet_balance_sats": int(balance * 1e8),
            "mining_address": self.mining_address,
        }

    def mine_blocks(self, count: int) -> list[str]:
        """Mine N blocks to the mining address."""
        hashes = self.rpc.generatetoaddress(count, self.mining_address)
        logger.info(f"Mined {count} blocks, new height={self.rpc.getblockcount()}")
        return hashes

    def create_funded_signed_tx(
        self, recipient: str, amount_sats: int, fee_rate: int = 5
    ) -> tuple[str, str]:
        """Create a funded and signed raw transaction. Returns (tx_hex, txid)."""
        amount_btc = amount_sats / 1e8
        wallet_rpc = self._wallet_rpc or BitcoinRPC(wallet_name=WALLET_NAME)

        # Create raw tx with output
        raw_hex = self.rpc.createrawtransaction([], [{recipient: round(amount_btc, 8)}])

        # Fund it (adds inputs + change) - requires wallet endpoint
        funded = wallet_rpc.fundrawtransaction(
            raw_hex, {"fee_rate": fee_rate, "changePosition": 1}
        )

        # Sign - requires wallet endpoint
        signed = wallet_rpc.signrawtransactionwithwallet(funded["hex"])
        if not signed.get("complete"):
            raise RuntimeError(f"Transaction signing incomplete: {signed.get('errors')}")

        tx_hex = signed["hex"]
        decoded = self.rpc.decoderawtransaction(tx_hex)
        txid = decoded["txid"]

        return tx_hex, txid

    def broadcast_tx(self, tx_hex: str) -> str:
        """Broadcast a raw transaction. Returns txid."""
        return self.rpc.sendrawtransaction(tx_hex)

    def get_tx_confirmation(self, txid: str) -> dict | None:
        """Check if a transaction is confirmed. Returns block info if confirmed."""
        try:
            tx = self.rpc.getrawtransaction(txid, True)
            if "blockhash" in tx:
                block = self.rpc.getblock(tx["blockhash"])
                return {
                    "confirmed": True,
                    "blockhash": tx["blockhash"],
                    "block_height": block["height"],
                    "confirmations": tx.get("confirmations", 0),
                }
            return {"confirmed": False, "in_mempool": True}
        except BitcoinRPCError as e:
            if e.code == -5:  # TX not found
                return {"confirmed": False, "in_mempool": False}
            raise


# Singleton
_wallet: WalletManager | None = None


def get_wallet() -> WalletManager:
    global _wallet
    if _wallet is None:
        _wallet = WalletManager()
    return _wallet
