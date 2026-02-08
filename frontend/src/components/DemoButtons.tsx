import { useState } from "react";
import {
  getChainStatus,
  createIntent,
  issuePreconfirmation,
  mineBlocks,
  verifyReceipt,
  invalidateBlock,
  refreshReceipt,
  topupMiner,
  listMiners,
} from "../api/client";
import { btnStyle, statusBadge } from "./styles";

interface Props {
  addLog: (msg: string) => void;
  refresh: () => void;
}

export default function DemoButtons({ addLog, refresh }: Props) {
  const [running, setRunning] = useState<string | null>(null);
  const [result, setResult] = useState<string | null>(null);

  const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

  const runSuccess = async () => {
    setRunning("success");
    setResult(null);
    try {
      addLog("=== SUCCESS SCENARIO ===");

      // Step 1: Get recipient address from chain
      const chain = await getChainStatus();
      const recipientAddr = chain.mining_address; // use mining address as recipient for demo
      addLog(`Chain height: ${chain.height}`);

      // Step 2: Create intent
      addLog("Creating intent...");
      const intent = await createIntent(recipientAddr, 50000);
      addLog(`Intent created: txid=${intent.txid.slice(0, 20)}...`);

      // Step 3: Issue preconfirmation (auto_broadcast=true)
      addLog("Issuing preconfirmation receipt...");
      const receipt = await issuePreconfirmation({
        intent_id: intent.intent_id,
        valid_for_blocks: 2,
        auto_broadcast: true,
        simulate_noncompliance: false,
      });
      addLog(`Receipt: ${receipt.receipt_id.slice(0, 12)}... status=${receipt.status}`);

      // Step 4: Mine 1 block to confirm
      addLog("Mining 1 block...");
      await mineBlocks(1);
      await sleep(500);

      // Step 5: Verify
      addLog("Verifying receipt...");
      const verify = await verifyReceipt(receipt.receipt_id);
      addLog(`Verification: ${verify.verification_status}`);
      addLog(`Sig valid: ${verify.signature_valid}, Hash valid: ${verify.commitment_hash_valid}`);
      addLog(`Reasons: ${verify.reasons.join("; ")}`);
      addLog("=== SUCCESS SCENARIO COMPLETE ===");

      setResult(`SUCCESS → ${verify.verification_status}`);
      refresh();
    } catch (e: any) {
      addLog(`Demo error: ${e.message}`);
      setResult("ERROR");
    }
    setRunning(null);
  };

  const runFailure = async () => {
    setRunning("failure");
    setResult(null);
    try {
      addLog("=== FAILURE SCENARIO ===");

      const chain = await getChainStatus();
      const recipientAddr = chain.mining_address;
      addLog(`Chain height: ${chain.height}`);

      // Create intent
      addLog("Creating intent...");
      const intent = await createIntent(recipientAddr, 30000);
      addLog(`Intent created: txid=${intent.txid.slice(0, 20)}...`);

      // Issue preconfirmation WITH noncompliance simulation
      addLog("Issuing receipt (simulate_noncompliance=true)...");
      const receipt = await issuePreconfirmation({
        intent_id: intent.intent_id,
        valid_for_blocks: 2,
        auto_broadcast: true,
        simulate_noncompliance: true,
      });
      addLog(`Receipt: ${receipt.receipt_id.slice(0, 12)}... status=${receipt.status}`);

      // Mine past expiry (valid_for_blocks=2, so mine 3)
      addLog("Mining 3 blocks past expiry...");
      await mineBlocks(3);
      await sleep(500);

      // Verify — should be VIOLATED
      addLog("Verifying receipt...");
      const verify = await verifyReceipt(receipt.receipt_id);
      addLog(`Verification: ${verify.verification_status}`);
      addLog(`Reasons: ${verify.reasons.join("; ")}`);
      addLog(`Bond slashed: ${verify.economic?.bond_slashed || 0} sats`);
      addLog("=== FAILURE SCENARIO COMPLETE ===");

      setResult(`FAILURE → ${verify.verification_status}`);
      refresh();
    } catch (e: any) {
      addLog(`Demo error: ${e.message}`);
      setResult("ERROR");
    }
    setRunning(null);
  };

  const runEquivocation = async () => {
    setRunning("equivocation");
    setResult(null);
    try {
      addLog("=== EQUIVOCATION SCENARIO ===");

      const chain = await getChainStatus();
      const recipientAddr = chain.mining_address;
      addLog(`Chain height: ${chain.height}`);

      // Create Intent 1 (will use some UTXOs)
      addLog("Creating Intent 1...");
      const intent1 = await createIntent(recipientAddr, 25000);
      addLog(`Intent 1 created: txid=${intent1.txid.slice(0, 20)}...`);

      // Issue receipt for Intent 1 (auto_broadcast=false to keep UTXOs unspent)
      addLog("Issuing Receipt 1 (no broadcast)...");
      const receipt1 = await issuePreconfirmation({
        intent_id: intent1.intent_id,
        valid_for_blocks: 2,
        auto_broadcast: false,  // Don't broadcast yet
        simulate_noncompliance: false,
      });
      addLog(`Receipt 1: ${receipt1.receipt_id.slice(0, 12)}... status=${receipt1.status}`);

      // Create Intent 2 (will try to use same UTXOs)
      addLog("Creating Intent 2 (same wallet UTXOs)...");
      const intent2 = await createIntent(recipientAddr, 28000);
      addLog(`Intent 2 created: txid=${intent2.txid.slice(0, 20)}...`);

      // Issue receipt for Intent 2 — should detect equivocation
      addLog("Issuing Receipt 2 (equivocation detection)...");
      const receipt2 = await issuePreconfirmation({
        intent_id: intent2.intent_id,
        valid_for_blocks: 2,
        auto_broadcast: false,
        simulate_noncompliance: false,
      });
      addLog(`Receipt 2: ${receipt2.receipt_id.slice(0, 12)}... status=${receipt2.status}`);

      if (receipt2.status === "EQUIVOCATED") {
        addLog("✓ Equivocation detected!");
        addLog(`Reason: ${receipt2.status_reason || "Conflict detected"}`);
        addLog(`Conflicts: ${receipt2.conflict_receipt_ids?.length || 0} receipts`);
        addLog(`Bond slashed: ${receipt2.economic?.bond_slashed || 0} sats`);
      } else {
        addLog(`⚠ Expected EQUIVOCATED, got ${receipt2.status}`);
      }

      addLog("=== EQUIVOCATION SCENARIO COMPLETE ===");
      setResult(`EQUIVOCATION → ${receipt2.status}`);
      refresh();
    } catch (e: any) {
      addLog(`Demo error: ${e.message}`);
      setResult("ERROR");
    }
    setRunning(null);
  };

  const runReorg = async () => {
    setRunning("reorg");
    setResult(null);
    try {
      addLog("=== REORG SCENARIO ===");

      const chain = await getChainStatus();
      const recipientAddr = chain.mining_address;
      addLog(`Initial chain height: ${chain.height}`);

      // Create intent and receipt
      addLog("Creating intent...");
      const intent = await createIntent(recipientAddr, 40000);
      addLog(`Intent: txid=${intent.txid.slice(0, 16)}...`);

      addLog("Issuing receipt...");
      const receipt = await issuePreconfirmation({
        intent_id: intent.intent_id,
        valid_for_blocks: 2,
        auto_broadcast: true,
        simulate_noncompliance: false,
      });
      const anchorHeight = receipt.message_fields.chain_anchor_height;
      const anchorHash = receipt.message_fields.chain_anchor_bestblockhash;
      addLog(`Receipt: ${receipt.receipt_id.slice(0, 12)}...`);
      addLog(`Anchor: height=${anchorHeight}, hash=${anchorHash.slice(0, 16)}...`);

      // Mine 2 blocks
      addLog("Mining 2 blocks...");
      await mineBlocks(2);
      await sleep(500);

      const chainAfterMine = await getChainStatus();
      addLog(`Chain after mining: height=${chainAfterMine.height}`);

      // Invalidate anchor block to cause reorg
      addLog(`Invalidating anchor block ${anchorHash.slice(0, 16)}...`);
      const invalidateResult = await invalidateBlock(anchorHash);
      addLog(`Reorg completed! New height: ${invalidateResult.new_height}, new tip: ${invalidateResult.new_tip.slice(0, 16)}...`);

      // Refresh receipt to detect reorg
      await sleep(500);
      addLog("Refreshing receipt...");
      const refreshed = await refreshReceipt(receipt.receipt_id);
      addLog(`Receipt status: ${refreshed.status}`);

      if (refreshed.status === "ANCHOR_REORGED") {
        addLog("✅ Anchor reorg detected!");
        addLog(`Bond released (not slashed): ${refreshed.economic?.bond_released || 0} sats`);
        if (refreshed.proofs?.reorg_detected) {
          addLog(`Active hash at anchor: ${refreshed.proofs.active_hash_at_anchor?.slice(0, 16)}...`);
          addLog(`Original anchor: ${refreshed.proofs.anchor_bestblockhash?.slice(0, 16)}...`);
        }
        setResult("ANCHOR_REORGED → Bond neutralized");
      } else {
        addLog(`⚠️  Status: ${refreshed.status}`);
        setResult(`Status: ${refreshed.status}`);
      }

      addLog("=== REORG SCENARIO COMPLETE ===");
      refresh();
    } catch (e: any) {
      addLog(`Demo error: ${e.message}`);
      setResult("ERROR");
    }
    setRunning(null);
  };

  const runCapacity = async () => {
    setRunning("capacity");
    setResult(null);
    try {
      addLog("=== CAPACITY EXHAUSTION SCENARIO ===");

      const chain = await getChainStatus();
      const recipientAddr = chain.mining_address;
      addLog(`Chain height: ${chain.height}`);

      // Get initial miner state
      const miners = await listMiners();
      const testMiner = miners.find(m => m.miner_id === "miner-1");
      if (!testMiner) {
        addLog("❌ Test miner not found");
        setResult("ERROR: Miner not found");
        return;
      }

      addLog(`Miner capacity: ${testMiner.bond_capacity_sats} sats`);
      addLog(`Available bond: ${testMiner.available_bond} sats`);
      addLog(`Reserved: ${testMiner.reserved_bond} sats, Slashed: ${testMiner.slashed_bond} sats`);

      // Keep issuing until capacity exhausted
      let issued = 0;
      let refusal = null;
      const maxAttempts = 20;  // Safety limit

      for (let i = 0; i < maxAttempts; i++) {
        try {
          addLog(`Attempt ${i + 1}: Creating intent...`);
          const intent = await createIntent(recipientAddr, 10000);

          addLog(`Issuing receipt (bond required: 10000 sats)...`);
          const receipt = await issuePreconfirmation({
            intent_id: intent.intent_id,
            valid_for_blocks: 2,
            auto_broadcast: false,
            simulate_noncompliance: false,
          });

          issued++;
          addLog(`✅ Receipt ${issued} issued: ${receipt.receipt_id.slice(0, 12)}...`);
        } catch (e: any) {
          // Check if it's capacity exhaustion
          if (e.message.includes("409") || e.message.includes("INSUFFICIENT_BOND")) {
            addLog(`🚫 Issuance refused: ${e.message}`);
            refusal = e.message;
            break;
          } else {
            throw e;  // Re-throw unexpected errors
          }
        }
      }

      if (refusal) {
        addLog(`✅ Capacity exhausted after ${issued} receipts!`);
        addLog(`Refusal error: ${refusal}`);
        setResult(`INSUFFICIENT_BOND after ${issued} receipts`);
      } else {
        addLog(`⚠️  Issued ${issued} receipts without hitting capacity limit`);
        setResult(`${issued} receipts issued`);
      }

      addLog("=== CAPACITY SCENARIO COMPLETE ===");
      refresh();
    } catch (e: any) {
      addLog(`Demo error: ${e.message}`);
      setResult("ERROR");
    }
    setRunning(null);
  };

  return (
    <div
      style={{
        display: "flex",
        gap: 12,
        alignItems: "center",
        marginBottom: 16,
        padding: "12px 16px",
        background: "#111",
        border: "1px solid #2a2a2a",
        borderRadius: 8,
        flexWrap: "wrap",
      }}
    >
      <span style={{ color: "#888", fontSize: 12, marginRight: 8 }}>
        One-Click Demo:
      </span>
      <button
        data-testid="demo-success-btn"
        style={{ ...btnStyle, background: "#22c55e" }}
        onClick={runSuccess}
        disabled={running !== null}
      >
        {running === "success" ? "Running..." : "▶ Success Scenario"}
      </button>
      <button
        data-testid="demo-failure-btn"
        style={{ ...btnStyle, background: "#ef4444" }}
        onClick={runFailure}
        disabled={running !== null}
      >
        {running === "failure" ? "Running..." : "▶ Failure Scenario"}
      </button>
      <button
        data-testid="demo-equivocation-btn"
        style={{ ...btnStyle, background: "#f59e0b" }}
        onClick={runEquivocation}
        disabled={running !== null}
      >
        {running === "equivocation" ? "Running..." : "▶ Equivocation Scenario"}
      </button>
      <button
        data-testid="demo-reorg-btn"
        style={{ ...btnStyle, background: "#8b5cf6" }}
        onClick={runReorg}
        disabled={running !== null}
      >
        {running === "reorg" ? "Running..." : "▶ Reorg Scenario"}
      </button>
      <button
        data-testid="demo-capacity-btn"
        style={{ ...btnStyle, background: "#06b6d4" }}
        onClick={runCapacity}
        disabled={running !== null}
      >
        {running === "capacity" ? "Running..." : "▶ Capacity Scenario"}
      </button>
      {result && (
        <span
          style={{
            ...statusBadge(
              result.includes("FULFILLED") ? "FULFILLED" : 
              result.includes("VIOLATED") ? "VIOLATED" : 
              result.includes("EQUIVOCATED") ? "EQUIVOCATED" :
              result.includes("ANCHOR_REORGED") ? "ANCHOR_REORGED" :
              result.includes("INSUFFICIENT_BOND") ? "VIOLATED" :
              "ISSUED"
            ),
            marginLeft: 8,
          }}
        >
          {result}
        </span>
      )}
    </div>
  );
}
