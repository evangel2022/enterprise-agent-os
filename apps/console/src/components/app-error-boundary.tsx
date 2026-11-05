import { Component, type ErrorInfo, type ReactNode } from "react";

import { Button, ErrorState } from "@eaos/ui";

interface AppErrorBoundaryProps {
  children: ReactNode;
}

interface AppErrorBoundaryState {
  hasError: boolean;
}

export class AppErrorBoundary extends Component<AppErrorBoundaryProps, AppErrorBoundaryState> {
  override state: AppErrorBoundaryState = { hasError: false };

  static getDerivedStateFromError(): AppErrorBoundaryState {
    return { hasError: true };
  }

  override componentDidCatch(error: Error, info: ErrorInfo): void {
    console.error("Unhandled Console render error", error.name, error.message, info.componentStack);
  }

  override render(): ReactNode {
    if (this.state.hasError) {
      return (
        <main className="flex min-h-dvh items-center justify-center bg-canvas px-4">
          <div className="w-full max-w-lg rounded-card border border-line bg-white p-4 shadow-card">
            <ErrorState
              title="The Console needs a refresh"
              description="An unexpected interface error occurred. No data was changed. Reload the Console to recover."
            />
            <div className="flex justify-center pb-2">
              <Button onClick={() => window.location.reload()}>Reload application</Button>
            </div>
          </div>
        </main>
      );
    }
    return this.props.children;
  }
}
