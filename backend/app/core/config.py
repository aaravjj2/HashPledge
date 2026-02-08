"""HashPledge configuration via environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Settings:
    """Application settings loaded from environment."""

    # Bitcoin Core RPC
    bitcoin_rpc_host: str = field(default_factory=lambda: os.getenv("BITCOIN_RPC_HOST", "127.0.0.1"))
    bitcoin_rpc_port: int = field(default_factory=lambda: int(os.getenv("BITCOIN_RPC_PORT", "18443")))
    bitcoin_rpc_user: str = field(default_factory=lambda: os.getenv("BITCOIN_RPC_USER", "hashpledge"))
    bitcoin_rpc_password: str = field(
        default_factory=lambda: os.getenv("BITCOIN_RPC_PASSWORD", "hashpledge_pass")
    )

    # Database
    database_url: str = field(
        default_factory=lambda: os.getenv("DATABASE_URL", "sqlite:///data/hashpledge.db")
    )

    # Miner key storage
    miner_key_path: str = field(
        default_factory=lambda: os.getenv("MINER_KEY_PATH", "/data/miner_keys")
    )

    # Server
    host: str = "0.0.0.0"
    port: int = 8000
    log_level: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO"))

    # Protocol defaults
    default_valid_for_blocks: int = 2
    default_fee_rate_sat_vb: int = 5
    initial_miner_bond: int = 1_000_000  # sats
    bond_per_preconfirm: int = 10_000  # sats reserved per receipt
    
    # MILESTONE 3: Bond capacity
    default_bond_capacity: int = field(
        default_factory=lambda: int(os.getenv("DEFAULT_BOND_CAPACITY", "100000"))
    )  # sats - max capacity per miner
    
    # Feature flags
    enable_equivocation_detection: bool = field(
        default_factory=lambda: os.getenv("ENABLE_EQUIVOCATION_DETECTION", "true").lower() == "true"
    )
    enable_reorg_detection: bool = field(
        default_factory=lambda: os.getenv("ENABLE_REORG_DETECTION", "true").lower() == "true"
    )
    enable_bond_capacity: bool = field(
        default_factory=lambda: os.getenv("ENABLE_BOND_CAPACITY", "true").lower() == "true"
    )
    enable_demo_topup: bool = field(
        default_factory=lambda: os.getenv("ENABLE_DEMO_TOPUP", "true").lower() == "true"
    )

    # Determinism: fixed clock for repeatable results
    fixed_now_unix: int | None = field(
        default_factory=lambda: int(os.getenv("FIXED_NOW_UNIX", "0")) or None
    )
    
    # Determinism: fixed seed for reproducible randomness (when needed)
    fixed_seed: int | None = field(
        default_factory=lambda: int(os.getenv("SEED", "0")) or None
    )

    @property
    def bitcoin_rpc_url(self) -> str:
        return (
            f"http://{self.bitcoin_rpc_user}:{self.bitcoin_rpc_password}"
            f"@{self.bitcoin_rpc_host}:{self.bitcoin_rpc_port}"
        )

    @property
    def sqlite_path(self) -> str:
        """Extract file path from sqlite URL."""
        url = self.database_url
        if url.startswith("sqlite:///"):
            return url[len("sqlite:///") :]
        return "hashpledge.db"


# Singleton
_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
