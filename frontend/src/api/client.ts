import type {
  ChainStatus,
  Intent,
  MineResult,
  Miner,
  Receipt,
  VerifyResult,
} from "../models/types";

// Use env var for API base URL, fallback to localhost:8000 for E2E/production
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";
const BASE = `${API_BASE_URL}/api`;

async function fetchJSON<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`API error ${res.status}: ${body}`);
  }
  return res.json();
}

// Chain
export const getChainStatus = () => fetchJSON<ChainStatus>(`${BASE}/chain/status`);

export const mineBlocks = (blocks: number) =>
  fetchJSON<MineResult>(`${BASE}/chain/mine`, {
    method: "POST",
    body: JSON.stringify({ blocks }),
  });

// Intents
export const createIntent = (recipient_address: string, amount_sats: number) =>
  fetchJSON<Intent>(`${BASE}/intents`, {
    method: "POST",
    body: JSON.stringify({ recipient_address, amount_sats }),
  });

export const listIntents = () => fetchJSON<Intent[]>(`${BASE}/intents`);

// Preconfirmations
export const issuePreconfirmation = (params: {
  intent_id: string;
  valid_for_blocks?: number;
  miner_id?: string;
  auto_broadcast?: boolean;
  simulate_noncompliance?: boolean;
}) =>
  fetchJSON<Receipt>(`${BASE}/preconfirm`, {
    method: "POST",
    body: JSON.stringify(params),
  });

export const listReceipts = () => fetchJSON<Receipt[]>(`${BASE}/receipts`);

export const getReceipt = (id: string) => fetchJSON<Receipt>(`${BASE}/receipts/${id}`);

export const refreshReceipt = (id: string) =>
  fetchJSON<Receipt>(`${BASE}/receipts/${id}/refresh`, { method: "POST" });

// Verification
export const verifyReceipt = (id: string) =>
  fetchJSON<VerifyResult>(`${BASE}/verify/receipt/${id}`);

// Miners
export const listMiners = () => fetchJSON<Miner[]>(`${BASE}/miners`);

export const topupMiner = (miner_id: string, amount_sats: number) =>
  fetchJSON<Miner>(`${BASE}/miners/${miner_id}/topup`, {
    method: "POST",
    body: JSON.stringify({ amount_sats }),
  });

// MILESTONE 2: Chain manipulation (reorg simulation)
export const invalidateBlock = (block_hash: string) =>
  fetchJSON<{success: boolean; invalidated_block: string; new_height: number; new_tip: string}>(
    `${BASE}/chain/invalidate`,
    {
      method: "POST",
      body: JSON.stringify({ block_hash }),
    }
  );

export const reconsiderBlock = (block_hash: string) =>
  fetchJSON<{success: boolean; reconsidered_block: string; new_height: number; new_tip: string}>(
    `${BASE}/chain/reconsider`,
    {
      method: "POST",
      body: JSON.stringify({ block_hash }),
    }
  );

export const reorgDemo = () =>
  fetchJSON<{
    success: boolean;
    initial: {height: number; tip: string};
    after_mine: {height: number; tip: string; mined_blocks: string[]};
    after_reorg: {height: number; tip: string; invalidated_block: string};
  }>(`${BASE}/chain/reorg_demo`, {method: "POST"});

export const getReceiptConflicts = (receipt_id: string) =>
  fetchJSON<{
    receipt_id: string;
    status: string;
    utxo_fingerprint?: string | null;
    has_conflicts: boolean;
    conflict_count: number;
    conflicts: any[];
    status_reason?: string | null;
  }>(`${BASE}/receipts/${receipt_id}/conflicts`);

// Health check
export const getHealth = () =>
  fetchJSON<{
    status: string;
    rpc_connected: boolean;
    wallet_ready?: boolean;
    db_path: string;
    fixed_now_unix: number | null;
    demo_mode: boolean;
    seed: string;
  }>(`${API_BASE_URL}/api/health`);
