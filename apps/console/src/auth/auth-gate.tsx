import type { QueryClient } from "@tanstack/react-query";
import { useEffect, type ReactNode } from "react";
import { useAuth } from "react-oidc-context";

import { LoadingState } from "@eaos/ui";

import { BrandMark } from "../components/layout/brand-mark";
import { LoginPage } from "../pages/login-page";
import { AuthSessionProvider } from "./auth-session";
import { setAuthNotice } from "./session-notice";

function AuthLoadingPage() {
  return (
    <main className="flex min-h-dvh items-center justify-center bg-canvas px-4 text-ink">
      <div className="w-full max-w-[360px] text-center">
        <div className="mb-6 flex justify-center">
          <BrandMark />
        </div>
        <LoadingState label="Checking your session…" />
      </div>
    </main>
  );
}

interface AuthGateProps {
  children: ReactNode;
  queryClient: QueryClient;
}

export function AuthGate({ children, queryClient }: AuthGateProps) {
  const auth = useAuth();
  const userId = auth.user?.profile.sub;

  useEffect(() => {
    queryClient.clear();
  }, [queryClient, userId]);

  if (auth.isLoading) {
    return <AuthLoadingPage />;
  }

  if (!auth.isAuthenticated || !auth.user) {
    return (
      <LoginPage
        onSignIn={() => {
          void auth.signinRedirect();
        }}
        isSigningIn={Boolean(auth.activeNavigator)}
        error={auth.error?.message}
      />
    );
  }

  const onUnauthorized = () => {
    setAuthNotice("Your session has expired. Sign in again to continue.");
    queryClient.clear();
    void auth.removeUser().catch(() => undefined);
  };

  return (
    <AuthSessionProvider
      accessToken={auth.user.access_token}
      onUnauthorized={onUnauthorized}
    >
      {children}
    </AuthSessionProvider>
  );
}
