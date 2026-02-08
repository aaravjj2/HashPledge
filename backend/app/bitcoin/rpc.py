"""Bitcoin Core JSON-RPC client with retry/backoff."""

from __future__ import annotations

import time
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger("bitcoin.rpc")


class BitcoinRPCError(Exception):
    """Error from Bitcoin Core RPC."""

    def __init__(self, code: int, message: str):
        self.code = code
        self.message = message
        super().__init__(f"RPC error {code}: {message}")


class BitcoinRPC:
    """Synchronous Bitcoin Core JSON-RPC client."""

    # Wallet-specific RPC commands that require /wallet/<name> endpoint
    _WALLET_COMMANDS = {
        "getnewaddress", "getbalance", "fundrawtransaction",
        "signrawtransactionwithwallet", "listunspent", 
        "walletcreatefundedpsbt", "walletprocesspsbt", "walletpassphrase",
        "sendtoaddress", "gettransaction"
    }

    def __init__(self, wallet_name: str | None = None) -> None:
        settings = get_settings()
        self.base_url = f"http://{settings.bitcoin_rpc_host}:{settings.bitcoin_rpc_port}"
        self.wallet_name = wallet_name
        self.auth = (settings.bitcoin_rpc_user, settings.bitcoin_rpc_password)
        self._id_counter = 0
        self._client = httpx.Client(timeout=30.0)

    def call(self, method: str, params: list[Any] | None = None) -> Any:
        """Execute an RPC call."""
        # Use wallet endpoint for wallet-specific commands
        url = self.base_url
        if method in self._WALLET_COMMANDS and self.wallet_name:
            url = f"{self.base_url}/wallet/{self.wallet_name}"
        
        self._id_counter += 1
        payload = {
            "jsonrpc": "1.0",
            "id": self._id_counter,
            "method": method,
            "params": params or [],
        }
        resp = self._client.post(url, json=payload, auth=self.auth)

        if resp.status_code == 500:
            # Bitcoin Core returns 500 for RPC errors with valid JSON body
            data = resp.json()
            err = data.get("error", {})
            raise BitcoinRPCError(err.get("code", -1), err.get("message", "Unknown RPC error"))

        resp.raise_for_status()
        data = resp.json()

        if data.get("error"):
            err = data["error"]
            raise BitcoinRPCError(err.get("code", -1), err.get("message", "Unknown"))

        return data.get("result")

    # ---- Convenience wrappers ----

    def getblockchaininfo(self) -> dict:
        return self.call("getblockchaininfo")

    def getblockcount(self) -> int:
        return self.call("getblockcount")

    def getbestblockhash(self) -> str:
        return self.call("getbestblockhash")

    def getblockhash(self, height: int) -> str:
        return self.call("getblockhash", [height])

    def getblock(self, blockhash: str, verbosity: int = 1) -> dict:
        return self.call("getblock", [blockhash, verbosity])

    def getmempoolinfo(self) -> dict:
        return self.call("getmempoolinfo")

    def getrawmempool(self) -> list[str]:
        return self.call("getrawmempool")

    def getrawtransaction(self, txid: str, verbose: bool = True) -> dict | str:
        return self.call("getrawtransaction", [txid, verbose])

    def sendrawtransaction(self, tx_hex: str) -> str:
        return self.call("sendrawtransaction", [tx_hex])

    def generatetoaddress(self, nblocks: int, address: str) -> list[str]:
        return self.call("generatetoaddress", [nblocks, address])

    def getnewaddress(self, label: str = "", address_type: str = "bech32") -> str:
        return self.call("getnewaddress", [label, address_type])

    def getbalance(self) -> float:
        return self.call("getbalance")

    def listwallets(self) -> list[str]:
        return self.call("listwallets")

    def createwallet(self, name: str) -> dict:
        return self.call("createwallet", [name])

    def loadwallet(self, name: str) -> dict:
        return self.call("loadwallet", [name])

    def walletcreatefundedpsbt(
        self, inputs: list, outputs: list, locktime: int = 0, options: dict | None = None
    ) -> dict:
        return self.call("walletcreatefundedpsbt", [inputs, outputs, locktime, options or {}])

    def walletprocesspsbt(self, psbt: str) -> dict:
        return self.call("walletprocesspsbt", [psbt])

    def finalizepsbt(self, psbt: str) -> dict:
        return self.call("finalizepsbt", [psbt])

    def createrawtransaction(self, inputs: list, outputs: list) -> str:
        return self.call("createrawtransaction", [inputs, outputs])

    def fundrawtransaction(self, hex_string: str, options: dict | None = None) -> dict:
        return self.call("fundrawtransaction", [hex_string, options or {}])

    def signrawtransactionwithwallet(self, hex_string: str) -> dict:
        return self.call("signrawtransactionwithwallet", [hex_string])

    def decoderawtransaction(self, hex_string: str) -> dict:
        return self.call("decoderawtransaction", [hex_string])

    def gettxout(self, txid: str, vout: int, include_mempool: bool = True) -> dict | None:
        return self.call("gettxout", [txid, vout, include_mempool])

    def listunspent(self, minconf: int = 0, maxconf: int = 9999999) -> list[dict]:
        return self.call("listunspent", [minconf, maxconf])


# Singleton
_rpc: BitcoinRPC | None = None


def get_rpc() -> BitcoinRPC:
    global _rpc
    if _rpc is None:
        _rpc = BitcoinRPC()
    return _rpc


def wait_for_rpc(max_retries: int = 30, delay: float = 2.0) -> BitcoinRPC:
    """Wait for Bitcoin Core RPC to be available."""
    rpc = get_rpc()
    for attempt in range(1, max_retries + 1):
        try:
            info = rpc.getblockchaininfo()
            logger.info(
                f"Bitcoin Core connected: chain={info['chain']}, height={info['blocks']}"
            )
            return rpc
        except Exception as e:
            if attempt == max_retries:
                logger.error(f"Bitcoin Core RPC not available after {max_retries} attempts")
                raise
            logger.info(f"Waiting for Bitcoin Core RPC (attempt {attempt}/{max_retries})...")
            time.sleep(delay)
    return rpc
