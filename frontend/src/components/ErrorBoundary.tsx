import React from "react";

interface Props {
  children: React.ReactNode;
}

interface State {
  hasError: boolean;
  error: Error | null;
  errorInfo: React.ErrorInfo | null;
}

export class ErrorBoundary extends React.Component<Props, State> {
  constructor(props: Props) {
    super(props);
    this.state = { hasError: false, error: null, errorInfo: null };
  }

  static getDerivedStateFromError(error: Error): Partial<State> {
    return { hasError: true, error };
  }

  componentDidCatch(error: Error, errorInfo: React.ErrorInfo) {
    this.setState({ errorInfo });
    console.error("React Error Boundary caught:", error, errorInfo);
  }

  render() {
    if (this.state.hasError) {
      const isE2EMode = import.meta.env.VITE_E2E_MODE === "1";
      
      return (
        <div
          data-testid="react-error-boundary"
          style={{
            padding: 32,
            maxWidth: 800,
            margin: "0 auto",
            background: "#1a1a1a",
            border: "2px solid #ef4444",
            borderRadius: 8,
          }}
        >
          <h1 style={{ color: "#ef4444", marginBottom: 16 }}>
            Application Error
          </h1>
          <p style={{ color: "#aaa", marginBottom: 16 }}>
            The application encountered an unexpected error. Please refresh the page.
          </p>
          
          {isE2EMode && this.state.error && (
            <details style={{ marginTop: 24 }}>
              <summary style={{ cursor: "pointer", color: "#f7931a" }}>
                Error Details (E2E Mode)
              </summary>
              <div style={{ marginTop: 12, padding: 16, background: "#0a0a0a", borderRadius: 4 }}>
                <pre style={{ color: "#ef4444", fontSize: 12, whiteSpace: "pre-wrap" }}>
                  {this.state.error.toString()}
                  {this.state.errorInfo && (
                    <>
                      {"\n\n"}
                      {this.state.errorInfo.componentStack}
                    </>
                  )}
                </pre>
              </div>
            </details>
          )}
        </div>
      );
    }

    return this.props.children;
  }
}
