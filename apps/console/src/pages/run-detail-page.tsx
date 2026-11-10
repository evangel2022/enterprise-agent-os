import { ArrowLeft, Terminal } from "lucide-react";
import { Link, useParams } from "react-router-dom";

import { ApiError } from "@eaos/api-client";
import { Button, Card, CardContent, ErrorState, LoadingState, PageHeader } from "@eaos/ui";

import { RunDetailCard } from "../components/runs/run-detail-card";
import { useDocumentTitle } from "../hooks/use-document-title";
import { presentError } from "../lib/errors";
import { useRunQuery } from "../lib/queries";

export function RunDetailPage() {
  const { runId } = useParams<{ runId: string }>();
  const query = useRunQuery(runId);
  useDocumentTitle("Run detail");
  const notFound = query.error instanceof ApiError && query.error.status === 404;

  return (
    <div>
      <Link
        to="/runs"
        className="inline-flex items-center gap-1.5 rounded-md text-[12px] font-medium text-ink-muted transition-colors hover:text-ink focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/20"
      >
        <ArrowLeft className="size-3.5" aria-hidden="true" />
        All runs
      </Link>

      <div className="mt-4">
        <PageHeader
          eyebrow="Operations"
          title="Run detail"
          description="Tenant-scoped execution record. Direct links reload from the API."
        />
      </div>

      <div className="mt-6">
        {query.isPending ? (
          <Card>
            <LoadingState label="Loading run…" />
          </Card>
        ) : query.isError || !query.data ? (
          <Card>
            <ErrorState
              title={notFound ? "Run not found" : "Run could not be loaded"}
              description={
                notFound
                  ? "This Run is not available in the current tenant."
                  : presentError(query.error).description
              }
              requestId={
                query.error instanceof ApiError ? query.error.requestId : undefined
              }
              onRetry={notFound ? undefined : () => void query.refetch()}
            />
          </Card>
        ) : (
          <div className="space-y-4">
            <RunDetailCard run={query.data} />
            <Card>
              <CardContent className="flex items-center gap-2 p-4 text-[11px] text-ink-subtle">
                <Terminal className="size-3.5" aria-hidden="true" />
                Raw input/output is displayed using the existing ExecutionRun contract.
              </CardContent>
            </Card>
            <Button asChild variant="secondary">
              <Link to="/runs">Back to Runs</Link>
            </Button>
          </div>
        )}
      </div>
    </div>
  );
}
