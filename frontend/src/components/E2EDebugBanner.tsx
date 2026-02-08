import { useEffect, useState } from "react";
import { getHealth } from "../api/client";

export function E2EDebugBanner() {
  const [healthStatus, setHealthStatus] = useState<string>("checking...");
  const [rpcConnected, setRpcConnected] = useState<boolean>(false);
  const [lastError, setLastError] = useState<string>("");
  
  const isE2EMode = import.meta.env.VITE_E2E_MODE === "1";
  const apiBaseUrl = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

  useEffect(() => {
    const checkHealth = async () => {
      try {
        const health = await getHealth();
        setHealthStatus(health.status);
        setRpcConnected(health.rpc_connected);
        setLastError("");
      } catch (e: any) {
        setHealthStatus("error");
        setLastError(e.message || "Health check failed");
      }
    };
    
    checkHealth();
    const interval = setInterval(checkHealth, 5000);
    return () => clearInterval(interval);
  }, []);

  if (!isE2EMode) return null;

  return (
    <div
      data-testid="e2e-debug-banner"
      style={{
        background: "#1a1a2e",
        border: "1px solid #f7931a",
        padding: "8px 16px",
        marginBottom: 16,
        borderRadius: 4,
        fontSize: 11,
        color: "#aaa",
        fontFamily: "monospace",
      }}
    >
      <div style={{ display: "flex", gap: 16, flexWrap: "wrap" }}>
        <span>
          <strong style={{ color: "#f7931a" }}>E2E Mode</strong>
        </span>
        <span>
          API: <strong style={{ color: "#fff" }}>{apiBaseUrl}</strong>
        </span>
        <span>
          Health:{" "}
          <strong style={{ color: healthStatus === "ok" ? "#10b981" : "#ef4444" }}>
            {healthStatus}
          </strong>
        </span>
        <span>
          RPC:{" "}
          <strong style={{ color: rpcConnected ? "#10b981" : "#666" }}>
            {rpcConnected ? "connected" : "disconnected"}
          </strong>
        </span>
        {lastError && (
          <span style={{ color: "#ef4444" }}>
            Error: {lastError}
          </span>
        )}
      </div>
    </div>
  );
}
