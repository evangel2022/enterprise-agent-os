import { zodResolver } from "@hookform/resolvers/zod";
import { ArrowLeft, Plus } from "lucide-react";
import { useForm } from "react-hook-form";
import { Link, useNavigate } from "react-router-dom";
import { z } from "zod";

import type { AgentCreateInput, AgentType, RiskLevel } from "@eaos/api-client";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Input,
  Label,
  PageHeader,
} from "@eaos/ui";

import { usePermissions } from "../auth/permissions";
import { agentTypeLabel } from "../features/agents/presentation";
import { useDocumentTitle } from "../hooks/use-document-title";
import { presentError } from "../lib/errors";
import { useCreateAgentMutation } from "../lib/queries";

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

export const createAgentSchema = z.object({
  slug: z
    .string()
    .trim()
    .min(1, "Slug is required.")
    .max(80, "Slug must be 80 characters or fewer.")
    .regex(/^[a-z0-9]+(?:-[a-z0-9]+)*$/, "Use lowercase letters, digits, and hyphens."),
  name: z.string().trim().min(1, "Name is required.").max(160, "Name is too long."),
  description: z.string().max(4000, "Description must be 4000 characters or fewer."),
  agent_type: z.enum(["assistant", "workflow", "integration"]),
  risk_level: z.enum(["low", "medium", "high"]),
  config: z.string().refine((value) => parseConfigObject(value) !== null, {
    message: "Configuration must be a JSON object.",
  }),
});

export type CreateAgentFormValues = z.infer<typeof createAgentSchema>;

const defaultConfig = JSON.stringify({ schema_version: 1, tags: [], declared_tools: [] }, null, 2);

export function NewAgentPage() {
  useDocumentTitle("New Agent");
  const navigate = useNavigate();
  const permissions = usePermissions();
  const canCreate = permissions.has("agent:create");
  const mutation = useCreateAgentMutation();
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<CreateAgentFormValues>({
    resolver: zodResolver(createAgentSchema),
    defaultValues: {
      slug: "",
      name: "",
      description: "",
      agent_type: "assistant",
      risk_level: "medium",
      config: defaultConfig,
    },
    mode: "onSubmit",
  });

  const submit = (values: CreateAgentFormValues) => {
    const config = parseConfigObject(values.config);
    if (!config) {
      return;
    }
    const input: AgentCreateInput = {
      slug: values.slug,
      name: values.name,
      description: values.description,
      agent_type: values.agent_type,
      risk_level: values.risk_level,
      config,
    };
    void mutation.mutate(input, {
      onSuccess: (agent) => {
        void navigate(`/agents/${agent.id}`, { state: { created: true } });
      },
    });
  };

  const error = mutation.isError ? presentError(mutation.error) : undefined;

  if (!canCreate) {
    return (
      <div>
        <Link
          to="/agents"
          className="inline-flex items-center gap-1.5 rounded-md text-[12px] font-medium text-ink-muted transition-colors hover:text-ink focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/20"
        >
          <ArrowLeft className="size-3.5" aria-hidden="true" />
          All agents
        </Link>
        <div className="mt-4">
          <PageHeader
            eyebrow="Agent registry"
            title="Create Agent unavailable"
            description="Your tenant role does not include agent:create permission."
          />
        </div>
        <Card className="mt-6 max-w-xl">
          <CardContent className="p-6">
            <p className="text-[13px] leading-6 text-ink-muted">
              You can continue to view the Agent registry, but Agent creation is restricted for your
              role. Ask a tenant owner or administrator if you need create access.
            </p>
            <Button asChild variant="secondary" className="mt-4">
              <Link to="/agents">Return to Agent Registry</Link>
            </Button>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div>
      <Link
        to="/agents"
        className="inline-flex items-center gap-1.5 rounded-md text-[12px] font-medium text-ink-muted transition-colors hover:text-ink focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/20"
      >
        <ArrowLeft className="size-3.5" aria-hidden="true" />
        All agents
      </Link>

      <div className="mt-4">
        <PageHeader
          eyebrow="Agent registry"
          title="New Agent"
          description="Create a draft Agent in the selected tenant. Status and revision are owned by the API."
          meta={
            <>
              <Badge variant="accent">Draft on create</Badge>
              <span className="text-[11px] text-ink-subtle">Tenant-scoped</span>
            </>
          }
        />
      </div>

      <form
        className="mt-6 grid max-w-3xl gap-5"
        onSubmit={(event) => {
          void handleSubmit(submit)(event);
        }}
      >
        <Card>
          <CardHeader>
            <CardTitle>Identity</CardTitle>
          </CardHeader>
          <CardContent className="grid gap-4 pt-4 sm:grid-cols-2">
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="agent-name">Name</Label>
              <Input id="agent-name" {...register("name")} aria-invalid={Boolean(errors.name)} />
              {errors.name ? (
                <p role="alert" className="text-[11px] text-danger">
                  {errors.name.message}
                </p>
              ) : null}
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="agent-slug">Slug</Label>
              <Input
                id="agent-slug"
                placeholder="customer-support-triage"
                {...register("slug")}
                aria-invalid={Boolean(errors.slug)}
              />
              {errors.slug ? (
                <p role="alert" className="text-[11px] text-danger">
                  {errors.slug.message}
                </p>
              ) : null}
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="agent-type">Agent type</Label>
              <select
                id="agent-type"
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

            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="agent-description">Description</Label>
              <textarea
                id="agent-description"
                className="min-h-[96px] w-full rounded-[10px] border border-line-strong bg-white px-3 py-2 text-sm text-ink focus-visible:border-accent focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/15"
                {...register("description")}
              />
              {errors.description ? (
                <p role="alert" className="text-[11px] text-danger">
                  {errors.description.message}
                </p>
              ) : null}
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="agent-risk">Risk level</Label>
              <select
                id="agent-risk"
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
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Configuration</CardTitle>
            <p className="mt-1 text-[12px] text-ink-muted">
              JSON object. The API requires schema_version: 1 and allows tags and declared_tools.
            </p>
          </CardHeader>
          <CardContent className="pt-4">
            <Label htmlFor="agent-config">Config JSON</Label>
            <textarea
              id="agent-config"
              spellCheck={false}
              className="mt-1.5 min-h-[220px] w-full rounded-[10px] border border-line-strong bg-[#fbfbfc] px-3 py-2 font-mono text-[12px] leading-5 text-ink focus-visible:border-accent focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-accent/15"
              {...register("config")}
              aria-invalid={Boolean(errors.config)}
            />
            {errors.config ? (
              <p role="alert" className="mt-1 text-[11px] text-danger">
                {errors.config.message}
              </p>
            ) : null}
          </CardContent>
        </Card>

        {error ? (
          <div
            role="alert"
            className="rounded-[10px] border border-danger/25 bg-danger-soft px-3.5 py-3 text-[12px] leading-5 text-danger"
          >
            {error.description}
            {error.requestId ? ` (Request ${error.requestId})` : ""}
          </div>
        ) : null}

        <div className="flex items-center gap-2">
          <Button type="submit" disabled={mutation.isPending}>
            <Plus aria-hidden="true" />
            {mutation.isPending ? "Creating…" : "Create Agent"}
          </Button>
          <Button asChild variant="ghost">
            <Link to="/agents">Cancel</Link>
          </Button>
        </div>
      </form>
    </div>
  );
}
