import { AlertTriangle, LogIn, ShieldCheck } from "lucide-react";
import { useState } from "react";

import { Badge, Button, Card, CardContent } from "@eaos/ui";

import { BrandMark } from "../components/layout/brand-mark";
import { consumeAuthNotice } from "../auth/session-notice";

interface LoginPageProps {
  onSignIn: () => void;
  isSigningIn?: boolean | undefined;
  error?: string | undefined;
  notice?: string | undefined;
}

export function LoginPage({
  onSignIn,
  isSigningIn = false,
  error,
  notice: noticeProp,
}: LoginPageProps) {
  const [storedNotice] = useState(() => consumeAuthNotice());
  const notice = noticeProp ?? storedNotice;

  return (
    <main className="flex min-h-dvh items-center justify-center bg-canvas px-4 py-10 text-ink">
      <div className="w-full max-w-[440px]">
        <div className="mb-8 flex items-center gap-3">
          <BrandMark />
          <div>
            <p className="text-[15px] font-semibold tracking-[-0.02em]">Enterprise Agent OS</p>
            <p className="mt-0.5 text-[11px] font-medium uppercase tracking-[0.08em] text-ink-subtle">
              Governance console
            </p>
          </div>
        </div>

        <Card className="overflow-hidden">
          <div className="border-b border-line bg-[#fbfbfc] px-6 py-5">
            <div className="flex items-center justify-between gap-3">
              <div className="flex size-10 items-center justify-center rounded-full bg-accent-soft text-accent">
                <ShieldCheck className="size-5" strokeWidth={1.8} aria-hidden="true" />
              </div>
              <Badge variant="accent">OIDC · PKCE</Badge>
            </div>
            <h1 className="mt-5 text-[24px] font-semibold tracking-[-0.03em]">
              Sign in to Console
            </h1>
            <p className="mt-2 text-[13px] leading-5 text-ink-muted">
              Authenticate with the EAOS Keycloak realm. The Console uses Authorization Code with
              PKCE and never asks for your password directly.
            </p>
          </div>

          <CardContent className="space-y-4 p-6">
            {notice ? (
              <div
                role="status"
                className="rounded-[9px] border border-warning/25 bg-warning-soft px-3 py-2.5 text-[12px] leading-5 text-warning"
              >
                {notice}
              </div>
            ) : null}

            {error ? (
              <div
                role="alert"
                className="flex gap-2.5 rounded-[9px] border border-danger/25 bg-danger-soft px-3 py-2.5 text-[12px] leading-5 text-danger"
              >
                <AlertTriangle className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
                <span>{error}</span>
              </div>
            ) : null}

            <Button className="w-full" onClick={onSignIn} disabled={isSigningIn}>
              <LogIn aria-hidden="true" />
              {isSigningIn ? "Redirecting to Keycloak…" : "Continue with Keycloak"}
            </Button>

            <p className="text-center text-[11px] leading-4 text-ink-subtle">
              You will be redirected to the configured identity provider. Access is limited to
              provisioned EAOS users.
            </p>
          </CardContent>
        </Card>
      </div>
    </main>
  );
}
