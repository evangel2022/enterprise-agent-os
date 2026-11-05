import type { LucideIcon } from "lucide-react";
import { ArrowRight, CircleDashed, Construction } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";

import {
  Badge,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  EmptyState,
  PageHeader,
  StatusBadge,
} from "@eaos/ui";

interface PlannedCapability {
  title: string;
  description: string;
}

interface PlannedModulePageProps {
  eyebrow: string;
  title: string;
  description: string;
  icon: LucideIcon;
  phase: string;
  summary: string;
  capabilities: readonly PlannedCapability[];
  children?: ReactNode;
}

export function PlannedModulePage({
  eyebrow,
  title,
  description,
  icon: Icon,
  phase,
  summary,
  capabilities,
}: PlannedModulePageProps) {
  return (
    <div>
      <PageHeader
        eyebrow={eyebrow}
        title={title}
        description={description}
        meta={
          <>
            <StatusBadge label="Not implemented" tone="warning" />
            <Badge variant="outline">{phase}</Badge>
            <span className="text-[11px] text-ink-subtle">No live data or actions</span>
          </>
        }
      />

      <div className="mt-6 space-y-5">
        <Card>
          <EmptyState
            icon={Construction}
            title={`${title} is not part of Phase 1-A`}
            description={summary}
          />
          <div className="flex justify-center border-t border-line px-5 py-3">
            <span className="inline-flex items-center gap-1.5 text-[11px] text-ink-subtle">
              <CircleDashed className="size-3.5" aria-hidden="true" />
              No data is requested, generated, or displayed for this module.
            </span>
          </div>
        </Card>

        <div className="grid grid-cols-1 gap-5 lg:grid-cols-[minmax(0,1.4fr)_minmax(280px,0.8fr)]">
          <Card>
            <CardHeader>
              <div>
                <CardTitle>Planned capability set</CardTitle>
                <p className="mt-1 text-[12px] text-ink-muted">
                  The implementation will be delivered incrementally in later phases.
                </p>
              </div>
              <Badge variant="outline">{phase}</Badge>
            </CardHeader>
            <CardContent className="pt-2">
              <ul className="divide-y divide-line">
                {capabilities.map((capability, index) => (
                  <li key={capability.title} className="flex gap-4 py-3.5">
                    <span className="mt-0.5 font-mono text-[10px] font-medium text-ink-subtle">
                      {String(index + 1).padStart(2, "0")}
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <h3 className="text-[13px] font-medium text-ink">{capability.title}</h3>
                        <StatusBadge
                          label="Not built"
                          tone="neutral"
                          showDot={false}
                          className="text-[10px]"
                        />
                      </div>
                      <p className="mt-1 text-[12px] leading-5 text-ink-muted">
                        {capability.description}
                      </p>
                    </div>
                  </li>
                ))}
              </ul>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <div>
                <CardTitle>What this release provides</CardTitle>
                <p className="mt-1 text-[12px] text-ink-muted">
                  A working foundation, without implied capabilities
                </p>
              </div>
            </CardHeader>
            <CardContent className="pt-4">
              <p className="text-[12px] leading-5 text-ink-muted">
                Phase 1-A delivers the engineering foundation, the Apple-style Console shell, a live
                FastAPI service, tenancy schema, and real PostgreSQL/Redis/OPA readiness checks.
                This module has no backend implementation yet, so it intentionally shows no records,
                counters, or controls.
              </p>
              <div className="mt-4 rounded-[10px] border border-line bg-[#fafafa] p-3">
                <p className="flex items-center gap-2 text-[11px] font-medium text-ink">
                  <Icon className="size-3.5 text-ink-muted" strokeWidth={1.9} aria-hidden="true" />
                  Safe current path
                </p>
                <p className="mt-1.5 text-[11px] leading-5 text-ink-muted">
                  Continue with the read-only agent inventory or inspect the API environment.
                </p>
                <div className="mt-3 flex flex-wrap gap-3">
                  <Link
                    to="/agents"
                    className="inline-flex items-center gap-1 text-[11px] font-medium text-accent hover:underline"
                  >
                    Browse Agents
                    <ArrowRight className="size-3" aria-hidden="true" />
                  </Link>
                  <Link
                    to="/settings"
                    className="inline-flex items-center gap-1 text-[11px] font-medium text-accent hover:underline"
                  >
                    API environment
                    <ArrowRight className="size-3" aria-hidden="true" />
                  </Link>
                </div>
              </div>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
