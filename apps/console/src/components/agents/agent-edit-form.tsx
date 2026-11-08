import { zodResolver } from "@hookform/resolvers/zod";
import { AlertTriangle } from "lucide-react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import {
  ApiError,
  type Agent,
  type AgentUpdateInput,
  type AgentType,
  type RiskLevel,
} from "@eaos/api-client";
import { Button, Card, CardContent, CardHeader, CardTitle, Input, Label } from "@eaos/ui";

import { agentTypeLabel } from "../../features/agents/presentation";
import { presentError } from "../../lib/errors";
import { useUpdateAgentMutation } from "../../lib/queries";

const agentTypeOptions: AgentType[] = ["assistant", "workflow", "integration"];
const riskOptions: RiskLevel[] = ["low", "medium", "high"];

function parseConfigObject(value: string): Record<string, unknown> | null {
  try {
    const parsed: unknown = JSON.parse(value);
    return parsed !== null && typeof parsed === "object" && !Array.isArray(parsed)
      ? (parsed as Record<string, unknown>)
      : null;
  } catch {
    return null;
  }
}

export const agentEditSchema = z.object({
  name: z.string().trim().min(1, "Name is required.").max(160, "Name is too long."),
  description: z.string().max(4000, "Description must be 4000 characters or fewer."),
  agent_type: z.enum(["assistant", "workflow", "integration"]),
  risk_level: z.enum(["low", "medium", "high"]),
  config: z.string().refine((value) => parseConfigObject(value) !== null, {
    message: "Configuration must be a JSON object.",
  }),
});

type AgentEditValues = z.infer<typeof agentEditSchema>;

export function AgentEditForm({
  agent,
  onCancel,
  onSaved,
  onRefresh,
}: {
  agent: Agent;
  onCancel: () => void;
  onSaved: (agent: Agent) => void;
  onRefresh: () => void;
}) {
  const mutation = useUpdateAgentMutation();
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<AgentEditValues>({
    resolver: zodResolver(agentEditSchema),
    defaultValues: {
      name: agent.name,
      description: agent.description,
      agent_type: agent.agent_type,
      risk_level: agent.risk_level,
      config: JSON.stringify(agent.config, null, 2),
    },
    mode: "onSubmit",
  });

  const submit = (values: AgentEditValues) => {
    const config = parseConfigObject(values.config);
    if (!config) {
      return;
    }
    const input: AgentUpdateInput = {
      name: values.name,
      description: values.description,
      agent_type: values.agent_type,
      risk_level: values.risk_level,
      config,
    };
    void mutation.mutate(
      { agent, input },
      {
        onSuccess: (updated) => {
          onSaved(updated);
        },
      },
    );
  };

  const error = mutation.isError ? presentError(mutation.error) : undefined;
  const isConflict = mutation.error instanceof ApiError && mutation.error.status === 412;

  return (
    <Card>
      <CardHeader>
        <CardTitle>Edit Agent</CardTitle>
        <p className="mt-1 text-[12px] text-ink-muted">
          Revision {agent.revision} · PATCH requires If-Match and creates a new revision.
        </p>
      </CardHeader>
      <CardContent className="pt-4">
        <form
          className="grid gap-4 sm:grid-cols-2"
          onSubmit={(event) => {
            void handleSubmit(submit)(event);
          }}
        >
          <div className="space-y-1.5 sm:col-span-2">
            <Label htmlFor="edit-agent-name">Name</Label>
            <Input id="edit-agent-name" {...register("name")} aria-invalid={Boolean(errors.name)} />
            {errors.name ? (
              <p role="alert" className="text-[11px] text-danger">
                {errors.name.message}
              </p>
            ) : null}
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="edit-agent-type">Agent type</Label>
            <select
              id="edit-agent-type"
              className="h-9 w-full rounded-[10px] border border-line-strong bg-white px-3 text-sm text-ink focus-visible:border-accent focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/15"
              {...register("agent_type")}
            >
              {agentTypeOptions.map((type) => (
                <option key={type} value={type}>
                  {agentTypeLabel[type]}
                </option>
              ))}
            </select>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="edit-agent-risk">Risk level</Label>
            <select
              id="edit-agent-risk"
              className="h-9 w-full rounded-[10px] border border-line-strong bg-white px-3 text-sm text-ink focus-visible:border-accent focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/15"
              {...register("risk_level")}
            >
              {riskOptions.map((risk) => (
                <option key={risk} value={risk}>
                  {risk}
                </option>
              ))}
            </select>
          </div>

          <div className="space-y-1.5 sm:col-span-2">
            <Label htmlFor="edit-agent-description">Description</Label>
            <textarea
              id="edit-agent-description"
              className="min-h-[90px] w-full rounded-[10px] border border-line-strong bg-white px-3 py-2 text-sm text-ink focus-visible:border-accent focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/15"
              {...register("description")}
            />
            {errors.description ? (
              <p role="alert" className="text-[11px] text-danger">
                {errors.description.message}
              </p>
            ) : null}
          </div>

          <div className="space-y-1.5 sm:col-span-2">
            <Label htmlFor="edit-agent-config">Config JSON</Label>
            <textarea
              id="edit-agent-config"
              spellCheck={false}
              className="min-h-[190px] w-full rounded-[10px] border border-line-strong bg-[#fbfbfc] px-3 py-2 font-mono text-[12px] leading-5 text-ink focus-visible:border-accent focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/15"
              {...register("config")}
              aria-invalid={Boolean(errors.config)}
            />
            {errors.config ? (
              <p role="alert" className="text-[11px] text-danger">
                {errors.config.message}
              </p>
            ) : null}
          </div>

          {error ? (
            <div
              role="alert"
              className="flex flex-wrap items-center gap-3 rounded-[10px] border border-danger/25 bg-danger-soft px-3 py-2.5 text-[12px] leading-5 text-danger sm:col-span-2"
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

          <div className="flex items-center gap-2 sm:col-span-2">
            <Button type="submit" disabled={mutation.isPending}>
              {mutation.isPending ? "Saving…" : "Save changes"}
            </Button>
            <Button type="button" variant="ghost" onClick={onCancel}>
              Cancel
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}
