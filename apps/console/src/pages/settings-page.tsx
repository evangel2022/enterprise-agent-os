import {
  ArrowRight,
  CircleCheck,
  CircleSlash,
  RefreshCw,
  RotateCcw,
  Server,
  ShieldCheck,
  SlidersHorizontal,
  Wifi,
} from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import {
  Badge,
  Button,
  Card,
  CardContent,
  CardFooter,
  CardHeader,
  CardTitle,
  ConfirmDialog,
  Label,
  LoadingState,
  PageHeader,
  StatusBadge,
  cn,
} from "@eaos/ui";

import { useDocumentTitle } from "../hooks/use-document-title";
import { API_BASE_URL } from "../lib/api";
import { formatLatency } from "../lib/format";
import { presentError } from "../lib/errors";
import { useLivenessQuery, useReadinessQuery } from "../lib/queries";
import { useUiStore } from "../stores/ui-store";

function PreferenceSwitch({
  id,
  label,
  description,
  checked,
  onChange,
}: {
  id: string;
  label: string;
  description: string;
  checked: boolean;
  onChange: (checked: boolean) => void;
}) {
  return (
    <div className="flex items-start justify-between gap-6 py-4 first:pt-0 last:pb-0">
      <div className="min-w-0">
        <Label id={`${id}-label`} htmlFor={id} className="text-[13px]">
          {label}
        </Label>
        <p id={`${id}-description`} className="mt-1 text-[12px] leading-5 text-ink-muted">
          {description}
        </p>
      </div>
      <button
        id={id}
        type="button"
        role="switch"
        aria-checked={checked}
        aria-labelledby={`${id}-label`}
        aria-describedby={`${id}-description`}
        onClick={() => onChange(!checked)}
        className={cn(
          "relative mt-0.5 h-[26px] w-[44px] shrink-0 rounded-full border transition-colors",
          "focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/20",
          checked ? "border-accent bg-accent" : "border-line-strong bg-[#e9e9ec]",
        )}
      >
        <span
          aria-hidden="true"
          className={cn(
            "absolute top-[3px] size-5 rounded-full bg-white shadow-[0_1px_3px_rgba(0,0,0,0.18)] transition-[left]",
            checked ? "left-[20px]" : "left-[3px]",
          )}
        />
        <span className="sr-only">{checked ? "On" : "Off"}</span>
      </button>
    </div>
  );
}

export function SettingsPage() {
  useDocumentTitle("Settings");
  const reduceMotion = useUiStore((state) => state.reduceMotion);
  const sidebarCollapsed = useUiStore((state) => state.sidebarCollapsed);
  const setReduceMotion = useUiStore((state) => state.setReduceMotion);
  const setSidebarCollapsed = useUiStore((state) => state.setSidebarCollapsed);
  const resetPreferences = useUiStore((state) => state.resetPreferences);
  const liveness = useLivenessQuery();
  const readiness = useReadinessQuery();
  const [resetOpen, setResetOpen] = useState(false);
  const [preferencesReset, setPreferencesReset] = useState(false);

  useEffect(() => {
    if (!preferencesReset) {
      return;
    }
    const timer = window.setTimeout(() => setPreferencesReset(false), 2500);
    return () => window.clearTimeout(timer);
  }, [preferencesReset]);

  const confirmReset = () => {
    resetPreferences();
    setResetOpen(false);
    setPreferencesReset(true);
  };

  const readinessStatus = readiness.isError
    ? "Unreachable"
    : readiness.isPending
      ? "Checking"
      : readiness.data?.status === "ready"
        ? "Ready"
        : "Degraded";
  const readinessTone = readiness.isError
    ? "danger"
    : readiness.data?.status === "ready"
      ? "success"
      : "warning";

  return (
    <div>
      <PageHeader
        eyebrow="System"
        title="Settings"
        description="Local Console preferences and a factual view of the API environment. OIDC authentication is active; tenant administration and production configuration remain outside Phase 1-A."
        meta={
          <>
            <Badge variant="outline">Console preferences</Badge>
            <StatusBadge label="OIDC authenticated" tone="success" />
          </>
        }
      />

      <div className="mt-6 grid grid-cols-1 items-start gap-5 xl:grid-cols-[minmax(0,1.35fr)_minmax(320px,0.85fr)]">
        <div className="space-y-5">
          <Card>
            <CardHeader>
              <div>
                <CardTitle>Console preferences</CardTitle>
                <p className="mt-1 text-[12px] text-ink-muted">
                  Applied immediately and stored only in this browser
                </p>
              </div>
              <SlidersHorizontal
                className="size-4 text-ink-subtle"
                strokeWidth={1.8}
                aria-hidden="true"
              />
            </CardHeader>
            <CardContent className="pt-4">
              <div className="divide-y divide-line">
                <PreferenceSwitch
                  id="reduce-motion"
                  label="Reduce motion"
                  description="Disable non-essential animation in the Console."
                  checked={reduceMotion}
                  onChange={setReduceMotion}
                />
                <PreferenceSwitch
                  id="collapsed-sidebar"
                  label="Collapse sidebar"
                  description="Use the compact icon-only sidebar on large screens."
                  checked={sidebarCollapsed}
                  onChange={setSidebarCollapsed}
                />
              </div>
            </CardContent>
            <CardFooter className="justify-between gap-4">
              <p className="text-[11px] text-ink-subtle">No user profile is stored on a server.</p>
              <Button variant="ghost" size="sm" onClick={() => setResetOpen(true)}>
                <RotateCcw aria-hidden="true" />
                Reset preferences
              </Button>
            </CardFooter>
          </Card>

          <Card>
            <CardHeader className="items-center">
              <div>
                <CardTitle>API environment</CardTitle>
                <p className="mt-1 text-[12px] text-ink-muted">
                  Live connection metadata reported by the FastAPI service
                </p>
              </div>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => {
                  void liveness.refetch();
                  void readiness.refetch();
                }}
                disabled={liveness.isFetching || readiness.isFetching}
              >
                <RefreshCw
                  className={cn((liveness.isFetching || readiness.isFetching) && "animate-spin")}
                  aria-hidden="true"
                />
                Re-check
              </Button>
            </CardHeader>
            <CardContent className="pt-4">
              <dl className="divide-y divide-line">
                <div className="flex items-center justify-between gap-4 py-3 first:pt-0">
                  <dt className="text-[12px] text-ink-muted">API base path</dt>
                  <dd className="font-mono text-[11px] text-ink">{API_BASE_URL}</dd>
                </div>
                <div className="flex items-center justify-between gap-4 py-3">
                  <dt className="text-[12px] text-ink-muted">Environment</dt>
                  <dd className="flex items-center gap-2 text-[12px] capitalize text-ink">
                    <Server className="size-3.5 text-ink-subtle" aria-hidden="true" />
                    {liveness.data?.environment ?? (liveness.isError ? "Unreachable" : "Loading…")}
                  </dd>
                </div>
                <div className="flex items-center justify-between gap-4 py-3">
                  <dt className="text-[12px] text-ink-muted">API version</dt>
                  <dd className="text-[12px] tabular-nums text-ink">
                    {liveness.data?.version ?? "—"}
                  </dd>
                </div>
                <div className="flex items-center justify-between gap-4 py-3">
                  <dt className="text-[12px] text-ink-muted">Dependency readiness</dt>
                  <dd>
                    <StatusBadge label={readinessStatus} tone={readinessTone} />
                  </dd>
                </div>
                {readiness.data ? (
                  <div className="py-3">
                    <dt className="text-[12px] text-ink-muted">Checks</dt>
                    <dd className="mt-2 grid gap-1.5">
                      {readiness.data.checks.map((check) => (
                        <div
                          key={check.name}
                          className="flex items-center justify-between rounded-lg bg-[#fafafa] px-2.5 py-1.5"
                        >
                          <span className="flex items-center gap-2 text-[11px] capitalize text-ink">
                            <span
                              className={cn(
                                "size-1.5 rounded-full",
                                check.status === "up" ? "bg-success" : "bg-danger",
                              )}
                              aria-hidden="true"
                            />
                            {check.name}
                          </span>
                          <span className="text-[10px] tabular-nums text-ink-subtle">
                            {formatLatency(check.latency_ms)}
                          </span>
                        </div>
                      ))}
                    </dd>
                  </div>
                ) : null}
              </dl>

              {liveness.isError || readiness.isError ? (
                <div className="mt-3 rounded-[10px] border border-[#f2d0c5] bg-danger-soft px-3 py-2.5 text-[11px] leading-5 text-danger">
                  {presentError(liveness.error ?? readiness.error).description}
                </div>
              ) : null}

              {liveness.isPending ? <LoadingState label="Contacting API…" compact /> : null}

              <div className="mt-4 rounded-[10px] border border-line bg-[#fafafa] p-3">
                <p className="flex items-center gap-2 text-[11px] font-medium text-ink">
                  <Wifi className="size-3.5 text-ink-subtle" aria-hidden="true" />
                  Available Phase 1-A endpoints
                </p>
                <ul className="mt-2 space-y-1.5 font-mono text-[10px] text-ink-muted">
                  <li className="flex items-center justify-between gap-3">
                    <span>GET /api/v1/health</span>
                    <Badge variant="outline">Liveness</Badge>
                  </li>
                  <li className="flex items-center justify-between gap-3">
                    <span>GET /api/v1/health/ready</span>
                    <Badge variant="outline">Readiness</Badge>
                  </li>
                  <li className="flex items-center justify-between gap-3">
                    <span>GET /api/v1/agents</span>
                    <Badge variant="outline">Seed read</Badge>
                  </li>
                </ul>
              </div>
            </CardContent>
          </Card>
        </div>

        <div className="space-y-5">
          <Card>
            <CardHeader>
              <div>
                <CardTitle>Security posture</CardTitle>
                <p className="mt-1 text-[12px] text-ink-muted">Explicit Phase 1-A boundaries</p>
              </div>
              <ShieldCheck
                className="size-4 text-ink-subtle"
                strokeWidth={1.8}
                aria-hidden="true"
              />
            </CardHeader>
            <CardContent className="pt-4">
              <div className="mb-4 flex items-start gap-2.5 rounded-[10px] border border-[#f2dfbd] bg-warning-soft px-3 py-2.5">
                <CircleSlash
                  className="mt-0.5 size-3.5 shrink-0 text-warning"
                  strokeWidth={2}
                  aria-hidden="true"
                />
                <p className="text-[11px] leading-5 text-warning">
                  OIDC authentication is active for this Console session. Tenant administration and
                  production authorization workflows are not implemented. Do not deploy this Console
                  as a governed production control plane yet.
                </p>
              </div>
              <ul className="space-y-3">
                {[
                  "No default administrator account or development login backdoor exists.",
                  "No database or infrastructure credentials are exposed to the browser.",
                  "Tenant tables reserve UUID keys and PostgreSQL RLS policy design.",
                  "Production RLS enforcement requires a dedicated non-superuser runtime role.",
                ].map((item) => (
                  <li
                    key={item}
                    className="flex items-start gap-2 text-[12px] leading-5 text-ink-muted"
                  >
                    <CircleCheck
                      className="mt-0.5 size-3.5 shrink-0 text-success"
                      strokeWidth={2}
                      aria-hidden="true"
                    />
                    {item}
                  </li>
                ))}
              </ul>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <div>
                <CardTitle>Phase 1-A scope</CardTitle>
                <p className="mt-1 text-[12px] text-ink-muted">Deliberately deferred modules</p>
              </div>
            </CardHeader>
            <CardContent className="pt-4">
              <ul className="divide-y divide-line">
                {[
                  { label: "Tools & MCP", to: "/tools", phase: "Phase 1-B" },
                  { label: "Policies", to: "/policies", phase: "Phase 1-B" },
                  { label: "Runs & Traces", to: "/runs", phase: "Phase 1-B" },
                  { label: "Approvals", to: "/approvals", phase: "Phase 1-B" },
                  { label: "Audit", to: "/audit", phase: "Phase 1-C" },
                ].map((module) => (
                  <li key={module.to}>
                    <Link
                      to={module.to}
                      className="group flex items-center justify-between gap-3 py-2.5 text-[12px] text-ink-muted transition-colors hover:text-ink focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/20"
                    >
                      {module.label}
                      <span className="flex items-center gap-1.5 text-[10px] text-ink-subtle">
                        {module.phase}
                        <ArrowRight
                          className="size-3 transition-transform group-hover:translate-x-0.5"
                          aria-hidden="true"
                        />
                      </span>
                    </Link>
                  </li>
                ))}
              </ul>
            </CardContent>
          </Card>
        </div>
      </div>

      <div role="status" aria-live="polite" className="sr-only">
        {preferencesReset ? "Console preferences were reset." : ""}
      </div>

      <ConfirmDialog
        open={resetOpen}
        onOpenChange={setResetOpen}
        title="Reset console preferences?"
        description="This restores the default sidebar and motion settings in this browser. It does not affect the API, tenant data, or any server configuration."
        confirmLabel="Reset preferences"
        onConfirm={confirmReset}
      />
    </div>
  );
}
