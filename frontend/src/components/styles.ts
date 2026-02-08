import React from "react";

export const panelStyle: React.CSSProperties = {
  background: "#111",
  border: "1px solid #2a2a2a",
  borderRadius: 8,
  padding: 16,
  minHeight: 200,
};

export const btnStyle: React.CSSProperties = {
  padding: "6px 14px",
  background: "#f7931a",
  color: "#000",
  border: "none",
  borderRadius: 4,
  cursor: "pointer",
  fontFamily: "inherit",
  fontWeight: 600,
  fontSize: 12,
};

export const labelStyle: React.CSSProperties = {
  color: "#888",
  fontSize: 11,
  textTransform: "uppercase",
  letterSpacing: 1,
};

export const valueStyle: React.CSSProperties = {
  color: "#e0e0e0",
  fontSize: 13,
};

export const rowStyle: React.CSSProperties = {
  display: "flex",
  justifyContent: "space-between",
  alignItems: "center",
  padding: "4px 0",
  borderBottom: "1px solid #1a1a1a",
};

export const inputStyle: React.CSSProperties = {
  width: "100%",
  padding: "6px 10px",
  background: "#1a1a1a",
  border: "1px solid #444",
  color: "#fff",
  borderRadius: 4,
  fontFamily: "inherit",
  fontSize: 12,
  marginTop: 4,
};

export const statusBadge = (status: string): React.CSSProperties => {
  const colors: Record<string, string> = {
    FULFILLED: "#22c55e",
    VIOLATED: "#ef4444",
    EQUIVOCATED: "#dc2626",  // Dark red for equivocation
    ANCHOR_REORGED: "#f59e0b",  // Amber for reorg
    BROADCAST: "#3b82f6",
    ISSUED: "#f59e0b",
    VALID: "#22c55e",
    INVALID: "#ef4444",
    CREATED: "#888",
  };
  return {
    display: "inline-block",
    padding: "2px 8px",
    borderRadius: 4,
    fontSize: 11,
    fontWeight: 700,
    background: colors[status] || "#666",
    color: "#000",
  };
};
