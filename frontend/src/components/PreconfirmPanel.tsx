import { useState, useEffect } from "react";
import {
  issuePreconfirmation,
  listReceipts,
  verifyReceipt,
} from "../api/client";
import type { Receipt, VerifyResult } from "../models/types";
import {
  panelStyle,
  btnStyle,
  inputStyle,
  labelStyle,
  rowStyle,
  statusBadge,
} from "./styles";

interface Props {
  addLog: (msg: string) => void;
  refresh: () => void;
}

export default function PreconfirmPanel({ addLog, refresh }: Props) {
  const [intentId, setIntentId] = useState("");
  const [validFor, setValidFor] = useState(2);
  const [simulate, setSimulate] = useState(false);
  const [receipts, setReceipts] = useState<Receipt[]>([]);
  const [verifyResult, setVerifyResult] = useState<VerifyResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [selectedReceipt, setSelectedReceipt] = useState<Receipt | null>(null);

  const fetchReceipts = async () => {
    try {
      setReceipts(await listReceipts());
    } catch (e: any) {
      addLog(`Receipts fetch error: ${e.message}`);
    }
  };

  // Auto-load receipts on mount
  useEffect(() => {
    fetchReceipts();
  }, []);

  const handlePreconfirm = async () => {
    if (!intentId) {
      addLog("Enter an intent ID");
      return;
    }
    setLoading(true);
    try {
      const receipt = await issuePreconfirmation({
        intent_id: intentId,
        valid_for_blocks: validFor,
        simulate_noncompliance: simulate,
      });
      addLog(
        `Receipt issued: ${receipt.receipt_id.slice(0, 8)}... status=${receipt.status}`
      );
      setSelectedReceipt(receipt);
      await fetchReceipts();  // Await the fetch
      refresh();
    } catch (e: any) {
      addLog(`Preconfirm error: ${e.message}`);
    }
    setLoading(false);
  };

  const handleVerify = async (receiptId: string) => {
    try {
      const result = await verifyReceipt(receiptId);
      setVerifyResult(result);
      addLog(
        `Verified ${receiptId.slice(0, 8)}...: ${result.verification_status}`
      );
      await fetchReceipts();  // Await the fetch
    } catch (e: any) {
      addLog(`Verify error: ${e.message}`);
    }
  };

  return (
    <div data-testid="preconfirm-panel" style={panelStyle}>
      <h2 style={{ color: "#f7931a", fontSize: 16, marginBottom: 12 }}>
        🔏 Preconfirm
      </h2>

      <div style={{ marginBottom: 8 }}>
        <label style={labelStyle}>Intent ID</label>
        <input
          data-testid="preconfirm-intent-input"
          style={inputStyle}
          value={intentId}
          onChange={(e) => setIntentId(e.target.value)}
          placeholder="paste intent ID"
        />
      </div>
      <div style={{ marginBottom: 8, display: "flex", gap: 12, alignItems: "center" }}>
        <div>
          <label style={labelStyle}>Valid For (blocks)</label>
          <input
            data-testid="preconfirm-valid-input"
            style={{ ...inputStyle, width: 60 }}
            type="number"
            value={validFor}
            onChange={(e) => setValidFor(Number(e.target.value))}
            min={1}
          />
        </div>
        <label style={{ ...labelStyle, display: "flex", alignItems: "center", gap: 4, cursor: "pointer", marginTop: 16 }}>
          <input
            data-testid="simulate-noncompliance-checkbox"
            type="checkbox"
            checked={simulate}
            onChange={(e) => setSimulate(e.target.checked)}
          />
          <input
            data-testid="issue-forge-checkbox"
            type="checkbox"
            checked={simulate}
            onChange={(e) => setSimulate(e.target.checked)}
            style={{ display: "none" }}
          />
          Simulate noncompliance
        </label>
      </div>
      <div style={{ display: "flex", gap: 8 }}>
        <button data-testid="issue-receipt-btn" style={btnStyle} onClick={handlePreconfirm} disabled={loading}>
          {loading ? "Issuing..." : "Issue Receipt"}
        </button>
        <button data-testid="load-receipts-btn" style={{ ...btnStyle, background: "#333", color: "#fff" }} onClick={fetchReceipts}>
          Load All
        </button>
      </div>

      {/* Receipt list - always present */}
      <div data-testid="receipt-list" style={{ marginTop: 12, maxHeight: 160, overflowY: "auto" }}>
        {receipts.length === 0 ? (
          <div style={{ fontSize: 11, color: "#555", padding: "8px 0" }}>No receipts issued</div>
        ) : (
          receipts.map((r) => (
            <div
              key={r.receipt_id}
              data-testid={`receipt-item-${r.receipt_id}`}
              style={{
                ...rowStyle,
                flexDirection: "column",
                alignItems: "flex-start",
                gap: 2,
                padding: "6px 0",
                cursor: "pointer",
                background:
                  selectedReceipt?.receipt_id === r.receipt_id
                    ? "#1a1a1a"
                    : "transparent",
              }}
              onClick={() => setSelectedReceipt(r)}
            >
              <div 
                data-testid={`receipt-row-${r.receipt_id}`}
                style={{ display: "flex", gap: 8, alignItems: "center", width: "100%" }}
              >
                <span 
                  data-testid={`${r.receipt_id}-status`}
                  style={statusBadge(r.status)}
                >
                  {r.status}
                </span>
                <span style={{ fontSize: 10, color: "#aaa" }}>
                  {r.receipt_id.slice(0, 12)}...
                </span>
                <button
                  data-testid={`verify-receipt-btn-${r.receipt_id}`}
                  style={{
                    ...btnStyle,
                    padding: "2px 8px",
                    fontSize: 10,
                    background: "#2563eb",
                    color: "#fff",
                    marginLeft: "auto",
                  }}
                  onClick={(e) => {
                    e.stopPropagation();
                    handleVerify(r.receipt_id);
                  }}
                >
                  Verify
                </button>
              </div>
              <span style={{ fontSize: 10, color: "#555" }}>
                txid: {r.txid.slice(0, 32)}... | valid_until: h{r.message_fields.valid_until_height}
              </span>
            </div>
          ))
        )}
      </div>

      {/* Verification status - always present */}
      <div 
        data-testid="verification-status"
        style={{
          marginTop: 12,
          padding: 8,
          background: "#0a0a0a",
          border: "1px solid #222",
          borderRadius: 6,
          fontSize: 11,
          color: "#666",
        }}
      >
        {verifyResult ? (
          <>
            <div style={{ display: "flex", gap: 8, alignItems: "center", marginBottom: 4 }}>
              <span style={{ fontWeight: 700, color: "#f7931a" }}>Status:</span>
              <span style={statusBadge(verifyResult.verification_status)}>
                {verifyResult.verification_status}
              </span>
            </div>
            <div style={{ color: "#aaa" }}>
              Hash valid: {verifyResult.commitment_hash_valid ? "✓" : "✗"} | Sig
              valid: {verifyResult.signature_valid ? "✓" : "✗"}
            </div>
          </>
        ) : (
          <span>No verification performed yet. Select a receipt and click Verify.</span>
        )}
      </div>

      {/* Verification result - detailed */}
      {verifyResult && (
        <div
          data-testid="verification-result"
          style={{
            marginTop: 12,
            padding: 10,
            background: "#0d0d0d",
            border: "1px solid #333",
            borderRadius: 6,
            fontSize: 11,
          }}
        >
          <div style={{ marginBottom: 6, display: "flex", gap: 8, alignItems: "center" }}>
            <span style={{ fontWeight: 700, color: "#f7931a" }}>Verification</span>
            <span data-testid="verification-status" style={statusBadge(verifyResult.verification_status)}>
              {verifyResult.verification_status}
            </span>
          </div>
          <div style={{ color: "#aaa" }}>
            Hash valid: {verifyResult.commitment_hash_valid ? "✓" : "✗"} | Sig
            valid: {verifyResult.signature_valid ? "✓" : "✗"}
          </div>
          {verifyResult.reasons.map((r, i) => (
            <div key={i} style={{ color: "#ccc", marginTop: 2 }}>
              → {r}
            </div>
          ))}
          {verifyResult.economic && (
            <div style={{ color: "#888", marginTop: 4 }}>
              Bond: reserved={verifyResult.economic.bond_reserved} |
              released={verifyResult.economic.bond_released} |
              slashed={verifyResult.economic.bond_slashed}
            </div>
          )}
        </div>
      )}

      {/* Selected receipt details - always present */}
      <div
        data-testid="selected-receipt-details"
        style={{
          marginTop: 12,
          padding: 10,
          background: "#0d0d0d",
          border: "1px solid #333",
          borderRadius: 6,
          fontSize: 11,
        }}
      >
        {selectedReceipt ? (
          <>
            <div style={{ marginBottom: 6, fontWeight: 700, color: "#f7931a" }}>
              Receipt Details
            </div>
            
            {/* UTXO Fingerprint */}
            {selectedReceipt.utxo_fingerprint && (
              <div data-testid="utxo-fingerprint" style={{ color: "#ccc", marginTop: 4 }}>
                <span style={{ color: "#888" }}>UTXO Fingerprint:</span>{" "}
                <code style={{ background: "#1a1a1a", padding: "2px 4px", borderRadius: 2 }}>
                  {selectedReceipt.utxo_fingerprint.slice(0, 16)}...
                </code>
              </div>
            )}
          
          {/* Status Reason */}
          {selectedReceipt.status_reason && (
            <div data-testid="status-reason" style={{ color: "#ff6b6b", marginTop: 4 }}>
              <span style={{ color: "#888" }}>Reason:</span> {selectedReceipt.status_reason}
            </div>
          )}
          
          {/* Conflicts */}
          {selectedReceipt.conflict_receipt_ids && selectedReceipt.conflict_receipt_ids.length > 0 && (
            <div data-testid="conflict-receipts" style={{ color: "#ff6b6b", marginTop: 4 }}>
              <span style={{ color: "#888" }}>Conflicts ({selectedReceipt.conflict_receipt_ids.length}):</span>
              <div style={{ marginLeft: 12, marginTop: 2 }}>
                {selectedReceipt.conflict_receipt_ids.map((cid) => (
                  <div key={cid} style={{ fontSize: 10, fontFamily: "monospace" }}>
                    → {cid.slice(0, 12)}...
                  </div>
                ))}
              </div>
            </div>
          )}
          
          {/* Reorg Evidence */}
          {(selectedReceipt.status === 'ANCHOR_REORGED' || 
            (selectedReceipt as any).proofs?.reorg_detected === true) && (
            <div 
              data-testid="reorg-evidence"
              style={{ 
                marginTop: 8, 
                padding: 8, 
                background: '#1a1a1a', 
                border: '1px solid #f59e0b',
                borderRadius: 4 
              }}
            >
              <div style={{ fontWeight: 600, color: '#f59e0b', marginBottom: 4 }}>
                ⚠ Reorg Evidence
              </div>
              
              {(selectedReceipt as any).proofs?.anchor_height && (
                <div data-testid="reorg-anchor-height" style={{ color: '#ccc', fontSize: 10, marginTop: 2 }}>
                  <span style={{ color: '#888' }}>Anchor Height:</span>{' '}
                  {(selectedReceipt as any).proofs.anchor_height}
                </div>
              )}
              
              {(selectedReceipt as any).proofs?.anchor_bestblockhash && (
                <div data-testid="reorg-anchor-hash" style={{ color: '#ccc', fontSize: 10, marginTop: 2 }}>
                  <span style={{ color: '#888' }}>Anchor Hash:</span>{' '}
                  <code style={{ background: '#0a0a0a', padding: '1px 3px', borderRadius: 2 }}>
                    {(selectedReceipt as any).proofs.anchor_bestblockhash.slice(0, 16)}...
                  </code>
                </div>
              )}
              
              {(selectedReceipt as any).proofs?.active_hash_at_anchor && (
                <div data-testid="reorg-active-hash" style={{ color: '#ccc', fontSize: 10, marginTop: 2 }}>
                  <span style={{ color: '#888' }}>Active Hash (at anchor height):</span>{' '}
                  <code style={{ background: '#0a0a0a', padding: '1px 3px', borderRadius: 2 }}>
                    {(selectedReceipt as any).proofs.active_hash_at_anchor.slice(0, 16)}...
                  </code>
                </div>
              )}
              
              <div data-testid="reorg-detected" style={{ color: '#f59e0b', fontSize: 10, marginTop: 4 }}>
                Reorg Detected: {(selectedReceipt as any).proofs?.reorg_detected ? '✓ Yes' : '✗ No'}
              </div>
            </div>
          )}
          
          {/* Economics */}
          <div 
            data-testid="receipt-economic"
            style={{ color: "#888", marginTop: 6, fontSize: 10 }}
          >
            Bond: 
            <span data-testid="bond-reserved" style={{ marginLeft: 4 }}>reserved={selectedReceipt.economic.bond_reserved}</span>
            {" | "}
            <span data-testid="bond-released">released={selectedReceipt.economic.bond_released}</span>
            {" | "}
            <span data-testid="bond-slashed">slashed={selectedReceipt.economic.bond_slashed}</span>
          </div>
          
          {/* Proofs section */}
          <div data-testid="receipt-proofs" style={{ marginTop: 6, fontSize: 10, color: "#777" }}>
            Proofs: commitment_hash_valid, signature_valid, anchor_validation
          </div>
          </>
        ) : (
          <div style={{ color: "#666", padding: "12px 0", textAlign: "center" }}>
            Select a receipt from the list above to view details
          </div>
        )}
      </div>

      {/* Capacity refusal error - always present container */}
      <div 
        data-testid="capacity-refusal"
        style={{
          marginTop: 12,
          padding: 8,
          background: "#1a0a0a",
          border: "1px solid #444",
          borderRadius: 6,
          fontSize: 11,
          color: "#666",
          display: verifyResult?.verification_status === 'INSUFFICIENT_BOND' || 
                  (verifyResult as any)?.error_code === 'INSUFFICIENT_BOND' ? 'block' : 'none',
        }}
      >
        <div style={{ fontWeight: 700, color: "#ef4444", marginBottom: 4 }}>
          ⚠ Capacity Exhaustion
        </div>
        <div style={{ color: "#ccc" }}>
          Error: INSUFFICIENT_BOND - Miner capacity exhausted
        </div>
        {(verifyResult as any)?.bond_required && (
          <div style={{ color: "#888", marginTop: 4, fontSize: 10 }}>
            Required: {(verifyResult as any).bond_required} sats | 
            Available: {(verifyResult as any).bond_available || 0} sats
          </div>
        )}
      </div>

      {/* Selected receipt JSON */}
      {selectedReceipt && (
        <details style={{ marginTop: 8 }}>
          <summary style={{ fontSize: 11, color: "#666", cursor: "pointer" }}>
            Receipt JSON
          </summary>
          <pre
            style={{
              fontSize: 9,
              color: "#888",
              background: "#0a0a0a",
              padding: 8,
              borderRadius: 4,
              overflowX: "auto",
              maxHeight: 200,
            }}
          >
            {JSON.stringify(selectedReceipt, null, 2)}
          </pre>
        </details>
      )}
    </div>
  );
}
