interface Props {
  logs: string[];
  onClear: () => void;
}

export default function LogPanel({ logs, onClear }: Props) {
  return (
    <div
      data-testid="log-panel"
      style={{
        background: "#0a0a0a",
        border: "1px solid #2a2a2a",
        borderRadius: 8,
        padding: 12,
      }}
    >
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          marginBottom: 8,
        }}
      >
        <span style={{ color: "#f7931a", fontSize: 13, fontWeight: 700 }}>
          Activity Log
        </span>
        <button
          data-testid="clear-log-btn"
          onClick={onClear}
          style={{
            padding: "2px 10px",
            background: "#222",
            color: "#888",
            border: "1px solid #333",
            borderRadius: 4,
            cursor: "pointer",
            fontSize: 11,
            fontFamily: "inherit",
          }}
        >
          Clear
        </button>
      </div>
      <div
        data-testid="log-list"
        style={{
          maxHeight: 200,
          overflowY: "auto",
          fontSize: 11,
          lineHeight: 1.6,
        }}
      >
        {logs.length === 0 ? (
          <span data-testid="log-empty" style={{ color: "#444" }}>No activity yet</span>
        ) : (
          logs.map((log, i) => (
            <div
              key={i}
              data-testid={`log-entry-${i}`}
              style={{
                color: log.includes("===")
                  ? "#f7931a"
                  : log.includes("error") || log.includes("VIOLATED")
                  ? "#ef4444"
                  : log.includes("FULFILLED")
                  ? "#22c55e"
                  : "#999",
                borderBottom: "1px solid #111",
                padding: "2px 0",
              }}
            >
              {log}
            </div>
          ))
        )}
      </div>
    </div>
  );
}
