export interface ChainStatus {
  height: number;
  bestblockhash: string;
  chain: string;
  mempool_size: number;
  wallet_balance_btc: number;
  wallet_balance_sats: number;
  mining_address: string;
}

export interface MineResult {
  mined_blocks: number;
  block_hashes: string[];
  new_height: number;
  bestblockhash: string;
}

export interface Intent {
  intent_id: string;
  tx_hex: string;
  txid: string;
  created_height: number;
  anchor_bestblockhash: string;
  recipient_address: string;
  amount_sats: number;
  fee_rate_sat_vb: number;
  status: string;
  created_at?: string;
}

export interface MessageFields {
  domain: string;
  miner_id: string;
  miner_pubkey_hex: string;
  chain_anchor_bestblockhash: string;
  chain_anchor_height: number;
  txid: string;
  valid_from_height: number;
  valid_until_height: number;
  issued_at_unix: number;
  policy_flags: string;
}

export interface ReceiptProofs {
  included_block_hash: string | null;
  included_height: number | null;
  violation_height: number | null;
  violation_reason: string | null;
  reorg_detected?: boolean;
  anchor_bestblockhash?: string;
  active_hash_at_anchor?: string;
}

export interface ReceiptEconomic {
  bond_reserved: number;
  bond_released: number;
  bond_slashed: number;
}

export interface Receipt {
  receipt_id: string;
  intent_id: string;
  commitment_hash: string;
  signature: string;
  txid: string;
  status: string;
  status_reason?: string | null;
  utxo_fingerprint?: string | null;
  conflict_receipt_ids?: string[];
  message_fields: MessageFields;
  proofs: ReceiptProofs;
  economic: ReceiptEconomic;
  created_at?: string;
  updated_at?: string;
}

export interface VerifyResult {
  receipt_id: string;
  verification_status: string;
  commitment_hash_valid: boolean;
  signature_valid: boolean;
  receipt_status: string;
  current_height: number;
  valid_until_height: number;
  reasons: string[];
  proofs: ReceiptProofs;
  economic: ReceiptEconomic;
  message_fields: MessageFields;
  canonical_message: string;
}

export interface Miner {
  miner_id: string;
  pubkey_hex: string;
  total_bond: number;
  reserved_bond: number;
  available_bond: number;
  slashed_bond: number;
  bond_capacity_sats: number;
  reputation: number;
  receipts_issued: number;
  receipts_fulfilled: number;
  receipts_violated: number;
  receipts_equivocated: number;
}
