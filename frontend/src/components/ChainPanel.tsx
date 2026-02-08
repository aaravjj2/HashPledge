import { useEffect, useState } from "react";
import { getChainStatus, mineBlocks } from "../api/client";
import type { ChainStatus as ChainStatusType } from "../models/types";
import { panelStyle, btnStyle, labelStyle, valueStyle, rowStyle } from "./styles";

interface Props {
  addLog: (msg: string) => void;
}

export default function ChainPanel({ addLog }: Props) {
  const [status, setStatus] = useState<ChainStatusType | null>(null);
  const [mining, setMining] = useState(false);
  const [blocksToMine, setBlocksToMine] = useState(1);

  const fetchStatus = async () => {
    try {
      const s = await getChainStatus();
      setStatus(s);
    } catch (e: any) {
      addLog(`Chain error: ${e.message}`);
    }
  };

  useEffect(() => { fetchStatus(); }, []);

  const handleMine = async () => {
    setMining(true);
    try {
      const result = await mineBlocks(blocksToMine);
      addLog(`Mined ${result.mined_blocks} blocks → height ${result.new_height}`);
      fetchStatus();
    } catch (e: any) {
      addLog(`Mining error: ${e.message}`);
    }
    setMining(false);
  };

  return (
    <div data-testid="chain-panel" style={panelStyle}>
      <h2 style={{ color: "#f7931a", fontSize: 16, marginBottom: 12 }}>⛓ Chain</h2>
      {status ? (
        <>
          <div style={rowStyle}>
            <span style={labelStyle}>Height</span>
            <span data-testid="chain-blockcount" style={valueStyle}>{status.height}</span>
          </div>
          {/* Hidden mining address for E2E tests to use */}
          <span data-testid="mining-address" style={{ display: "none" }}>{status.mining_address}</span>
          <div style={rowStyle}>
            <span style={labelStyle}>Best Block</span>
            <span style={{ ...valueStyle, fontSize: 10, wordBreak: "break-all" }}>
              {status.bestblockhash}
            </span>
          </div>
          <div style={rowStyle}>
            <span style={labelStyle}>Mempool</span>
            <span style={valueStyle}>{status.mempool_size} txs</span>
          </div>
          <div style={rowStyle}>
            <span style={labelStyle}>Balance</span>
            <span style={valueStyle}>
              {status.wallet_balance_btc.toFixed(4)} BTC ({status.wallet_balance_sats.toLocaleString()} sats)
            </span>
          </div>
          <div style={{ marginTop: 12, display: "flex", gap: 8, alignItems: "center" }}>
            <input
              data-testid="mine-blocks-input"
              type="number"
              min={1}
              max={100}
              value={blocksToMine}
              onChange={(e) => setBlocksToMine(Number(e.target.value))}
              style={{
                width: 50,
                padding: "4px 8px",
                background: "#1a1a1a",
                border: "1px solid #444",
                color: "#fff",
                borderRadius: 4,
                fontFamily: "inherit",
              }}
            />
            <button data-testid="mine-blocks-btn" style={btnStyle} onClick={handleMine} disabled={mining}>
              {mining ? "Mining..." : "Mine Blocks"}
            </button>
            <button data-testid="refresh-chain-btn" style={{ ...btnStyle, background: "#333" }} onClick={fetchStatus}>
              Refresh
            </button>
          </div>
        </>
      ) : (
        <div>
          <p style={{ color: "#666", fontSize: 12 }}>Loading chain status...</p>
          <div data-testid="chain-blockcount" style={{ display: 'none' }}>0</div>
        </div>
      )}
    </div>
  );
}
