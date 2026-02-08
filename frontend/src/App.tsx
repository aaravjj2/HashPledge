import { useState } from "react";
import ChainPanel from "./components/ChainPanel";
import IntentPanel from "./components/IntentPanel";
import PreconfirmPanel from "./components/PreconfirmPanel";
import { MinerPanel } from "./components/MinerPanel";
import DemoButtons from "./components/DemoButtons";
import LogPanel from "./components/LogPanel";
import { E2EDebugBanner } from "./components/E2EDebugBanner";
import { ErrorBoundary } from "./components/ErrorBoundary";

export default function App() {
  const [logs, setLogs] = useState<string[]>([]);
  const [refreshKey, setRefreshKey] = useState(0);

  const addLog = (msg: string) => {
    const ts = new Date().toLocaleTimeString();
    setLogs((prev) => [...prev, `[${ts}] ${msg}`]);
  };

  const refresh = () => setRefreshKey((k) => k + 1);

  return (
    <ErrorBoundary>
      <div data-testid="app-root" style={styles.container}>
        <header style={styles.header}>
          <h1 style={styles.title}>
            <span style={styles.hash}>#</span>HashPledge
          </h1>
          <p style={styles.subtitle}>
            PoW-Aligned Bitcoin Preconfirmation Receipts
          </p>
        </header>

        <E2EDebugBanner />

        <DemoButtons addLog={addLog} refresh={refresh} />

      <div style={styles.panels}>
        <ChainPanel key={`chain-${refreshKey}`} addLog={addLog} />
        <IntentPanel key={`intent-${refreshKey}`} addLog={addLog} refresh={refresh} />
        <PreconfirmPanel key={`preconfirm-${refreshKey}`} addLog={addLog} refresh={refresh} />
        <MinerPanel key={`miner-${refreshKey}`} />
      </div>

      <LogPanel logs={logs} onClear={() => setLogs([])} />
    </div>
    </ErrorBoundary>
  );
}

const styles: Record<string, React.CSSProperties> = {
  container: {
    maxWidth: 1400,
    margin: "0 auto",
    padding: "20px",
  },
  header: {
    textAlign: "center",
    marginBottom: 24,
    borderBottom: "1px solid #333",
    paddingBottom: 16,
  },
  title: {
    fontSize: 28,
    fontWeight: 700,
    color: "#f7931a",
    letterSpacing: 2,
  },
  hash: {
    color: "#ffffff",
  },
  subtitle: {
    fontSize: 13,
    color: "#888",
    marginTop: 4,
  },
  panels: {
    display: "grid",
    gridTemplateColumns: "1fr 1fr 1fr",
    gap: 16,
    marginBottom: 16,
  },
};
