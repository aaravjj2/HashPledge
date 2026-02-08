import { useState, useEffect } from "react";
import { createIntent, listIntents } from "../api/client";
import type { Intent } from "../models/types";
import { panelStyle, btnStyle, inputStyle, labelStyle, valueStyle, rowStyle, statusBadge } from "./styles";

interface Props {
  addLog: (msg: string) => void;
  refresh: () => void;
}

export default function IntentPanel({ addLog, refresh }: Props) {
  const [recipient, setRecipient] = useState("");
  const [amount, setAmount] = useState(50000);
  const [intents, setIntents] = useState<Intent[]>([]);
  const [loading, setLoading] = useState(false);

  const fetchIntents = async () => {
    try {
      const list = await listIntents();
      setIntents(list);
    } catch (e: any) {
      addLog(`Intents fetch error: ${e.message}`);
    }
  };

  // Auto-load intents on mount
  useEffect(() => {
    fetchIntents();
  }, []);

  const handleCreate = async () => {
    if (!recipient) {
      addLog("Enter a recipient address");
      return;
    }
    setLoading(true);
    try {
      const intent = await createIntent(recipient, amount);
      addLog(`Intent created: ${intent.intent_id.slice(0, 8)}... txid=${intent.txid.slice(0, 16)}...`);
      await fetchIntents();  // Await the fetch to ensure UI updates
      refresh();
    } catch (e: any) {
      addLog(`Intent error: ${e.message}`);
    }
    setLoading(false);
  };

  return (
    <div data-testid="intent-panel" style={panelStyle}>
      <h2 style={{ color: "#f7931a", fontSize: 16, marginBottom: 12 }}>📝 Intents</h2>

      <div style={{ marginBottom: 8 }}>
        <label style={labelStyle}>Recipient Address</label>
        <input
          data-testid="intent-recipient-input"
          style={inputStyle}
          value={recipient}
          onChange={(e) => setRecipient(e.target.value)}
          placeholder="bcrt1q... (regtest bech32)"
        />
      </div>
      <div style={{ marginBottom: 8 }}>
        <label style={labelStyle}>Amount (sats)</label>
        <input
          data-testid="intent-amount-input"
          style={inputStyle}
          type="number"
          value={amount}
          onChange={(e) => setAmount(Number(e.target.value))}
          min={546}
        />
      </div>
      <div style={{ display: "flex", gap: 8 }}>
        <button data-testid="create-intent-btn" style={btnStyle} onClick={handleCreate} disabled={loading}>
          {loading ? "Creating..." : "Create Intent"}
        </button>
        <button data-testid="load-intents-btn" style={{ ...btnStyle, background: "#333", color: "#fff" }} onClick={fetchIntents}>
          Load All
        </button>
      </div>

      {/* Intent list - always present */}
      <div data-testid="intent-list" style={{ marginTop: 12, maxHeight: 200, overflowY: "auto" }}>
        {intents.length === 0 ? (
          <div style={{ fontSize: 11, color: "#555", padding: "8px 0" }}>No intents created</div>
        ) : (
          intents.map((i) => (
            <div 
              key={i.intent_id} 
              data-testid={`intent-item-${i.intent_id}`}
              style={{ ...rowStyle, flexDirection: "column", alignItems: "flex-start", gap: 2, padding: "6px 0" }}
            >
              <div style={{ display: "flex", gap: 8, alignItems: "center", width: "100%" }}>
                <span style={statusBadge(i.status)}>{i.status}</span>
                <span style={{ fontSize: 11, color: "#aaa" }}>{i.amount_sats.toLocaleString()} sats</span>
                <button
                  data-testid={`issue-receipt-btn-${i.intent_id}`}
                  style={{
                    ...btnStyle,
                    padding: "2px 8px",
                    fontSize: 10,
                    background: "#2563eb",
                    color: "#fff",
                    marginLeft: "auto",
                  }}
                  onClick={() => {
                    // Copy intent ID to preconfirm panel input
                    const input = document.querySelector('[data-testid="preconfirm-intent-input"]') as HTMLInputElement;
                    if (input) {
                      input.value = i.intent_id;
                      input.dispatchEvent(new Event('input', { bubbles: true }));
                    }
                    addLog(`Intent ${i.intent_id.slice(0, 8)}... ready for preconfirmation`);
                  }}
                >
                  Issue Receipt
                </button>
              </div>
              <span 
                data-testid={`intent-txid-${i.intent_id}`}
                style={{ fontSize: 10, color: "#666", wordBreak: "break-all" }}
              >
                txid: {i.txid}
              </span>
              <span style={{ fontSize: 10, color: "#555" }}>
                id: {i.intent_id}
              </span>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
