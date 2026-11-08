import { AlertTriangle } from "lucide-react";
import { useState } from "react";

import { ApiError, type Agent } from "@eaos/api-client";
import { Button, Card, CardContent, CardHeader, CardTitle, Label } from "@eaos/ui";

import { presentError } from "../../lib/errors";
import { useArchiveAgentMutation, useRestoreAgentMutation } from "../../lib/queries";

export function AgentReasonForm({
  agent,
  action,
  onCancel,
  onSaved,
  onRefresh,
}: {
  agent: Agent;
  action: "archive" | "restore";
  onCancel: () => void;
  onSaved: (agent: Agent) => void;
  onRefresh: () => void;
}) {
  const [reason, setReason] = useState("");
  const archive = useArchiveAgentMutation();
  const restore = useRestoreAgentMutation();
  const mutation = action === "archive" ? archive : restore;
  const error = mutation.isError ? presentError(mutation.error) : undefined;
  const isConflict = mutation.error instanceof ApiError && mutation.error.status === 412;

  const submit = () => {
    if (!reason.trim()) {
      return;
    }
    void mutation.mutate(
      { agent, reason: reason.trim() },
      {
        onSuccess: (updated) => {
          onSaved(updated);
        },
      },
    );
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>{action === "archive" ? "Archive Agent" : "Restore Agent"}</CardTitle>
        <p className="mt-1 text-[12px] text-ink-muted">
          {action === "archive"
            ? "Archiving requires a reason and creates an append-only event."
            : "Restoring returns the Agent to draft and requires a reason."}
        </p>
      </CardHeader>
      <CardContent className="space-y-3 pt-4">
        <div className="space-y-1.5">
          <Label htmlFor={`${action}-reason`}>Reason</Label>
          <textarea
            id={`${action}-reason`}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            className="min-h-[80px] w-full rounded-[10px] border border-line-strong bg-white px-3 py-2 text-sm text-ink focus-visible:border-accent focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/15"
            placeholder={`Why is this Agent being ${action === "archive" ? "archived" : "restored"}?`}
          />
        </div>

        {error ? (
          <div
            role="alert"
            className="flex flex-wrap items-center gap-3 rounded-[10px] border border-danger/25 bg-danger-soft px-3 py-2.5 text-[12px] leading-5 text-danger"
          >
            <AlertTriangle className="size-4 shrink-0" aria-hidden="true" />
            <span className="min-w-0 flex-1">
              {isConflict
                ? "This Agent changed since it was loaded. Refresh before retrying."
                : error.description}
              {error.requestId ? ` (Request ${error.requestId})` : ""}
            </span>
            {isConflict ? (
              <Button type="button" variant="secondary" size="sm" onClick={onRefresh}>
                Refresh
              </Button>
            ) : null}
          </div>
        ) : null}

        <div className="flex items-center gap-2">
          <Button
            type="button"
            variant={action === "archive" ? "secondary" : "primary"}
            onClick={submit}
            disabled={mutation.isPending || !reason.trim()}
          >
            {mutation.isPending
              ? action === "archive"
                ? "Archiving…"
                : "Restoring…"
              : action === "archive"
                ? "Confirm archive"
                : "Confirm restore"}
          </Button>
          <Button type="button" variant="ghost" onClick={onCancel}>
            Cancel
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
