/**
 * ErrorBoundary.jsx
 * FIX #13: React Error Boundary that catches rendering errors and prevents
 * the entire app from crashing.  Wraps top-level route components.
 *
 * Usage:
 *   <ErrorBoundary>
 *     <SomeComponent />
 *   </ErrorBoundary>
 *
 *   or with a custom fallback:
 *   <ErrorBoundary fallback={<MyCustomErrorUI />}>
 *     <SomeComponent />
 *   </ErrorBoundary>
 */

import React from "react";

class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null, errorInfo: null };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, error };
  }

  componentDidCatch(error, errorInfo) {
    // Log to console in development; replace with a real error-reporting
    // service (Sentry, Datadog, etc.) in production.
    console.error("[ErrorBoundary] Uncaught error:", error, errorInfo);
    this.setState({ errorInfo });
  }

  handleReset = () => {
    this.setState({ hasError: false, error: null, errorInfo: null });
  };

  render() {
    if (this.state.hasError) {
      if (this.props.fallback) {
        return this.props.fallback;
      }

      return (
        <div
          role="alert"
          style={{
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "center",
            minHeight: "60vh",
            padding: "2rem",
            textAlign: "center",
            fontFamily: "system-ui, sans-serif",
          }}
        >
          <h2 style={{ color: "#dc2626", marginBottom: "1rem" }}>
            Something went wrong
          </h2>
          <p style={{ color: "#6b7280", marginBottom: "1.5rem", maxWidth: "480px" }}>
            An unexpected error occurred in this part of the application.
            You can try to recover by clicking the button below, or refresh the page.
          </p>
          {process.env.NODE_ENV === "development" && this.state.error && (
            <pre
              style={{
                background: "#fef2f2",
                border: "1px solid #fca5a5",
                borderRadius: "6px",
                padding: "1rem",
                maxWidth: "640px",
                overflowX: "auto",
                fontSize: "0.8rem",
                color: "#7f1d1d",
                marginBottom: "1.5rem",
                textAlign: "left",
              }}
            >
              {this.state.error.toString()}
              {this.state.errorInfo?.componentStack}
            </pre>
          )}
          <button
            onClick={this.handleReset}
            style={{
              background: "#2563eb",
              color: "white",
              border: "none",
              borderRadius: "6px",
              padding: "0.6rem 1.5rem",
              cursor: "pointer",
              fontSize: "0.9rem",
            }}
          >
            Try to recover
          </button>
        </div>
      );
    }

    return this.props.children;
  }
}

export default ErrorBoundary;
