"use client";

import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { BeaconLoader } from "@/components/brand/BeaconLoader";
import { ApiError, api } from "@/lib/api";
import { Badge, Card, ErrorState, PageHeader, Stat } from "@/components/ui/primitives";
import { formatDepartment } from "@/lib/nav";
import { useApiResource } from "@/lib/use-api-resource";

const nf = new Intl.NumberFormat("en-US");

export default function AgentDetailPage() {
  const params = useParams<{ id: string }>();
  const key = decodeURIComponent(params.id);

  const agent = useApiResource((ws, signal) => api.agent(key, ws, signal), [key]);
  const tasks = useApiResource((ws, signal) => api.agentTasks(key, ws, signal), [key]);

  const back = (
    <Link href="/agents" className="mb-4 inline-flex items-center gap-1.5 text-sm text-muted hover:text-fg">
      <ArrowLeft size={14} aria-hidden="true" /> All agents
    </Link>
  );

  if (agent.loading && !agent.data) return <BeaconLoader fullscreen label="Loading agent" />;

  if (agent.error) {
    const notFound = agent.error instanceof ApiError && agent.error.status === 404;
    return (
      <>
        {back}
        {notFound ? (
          <Card className="p-8 text-center">
            <h1 className="text-lg font-semibold">Agent not found</h1>
            <p className="mt-2 text-sm text-muted">
              No agent with key <span className="font-mono">{key}</span> exists.
            </p>
          </Card>
        ) : (
          <ErrorState error={agent.error} onRetry={agent.reload} />
        )}
      </>
    );
  }
  if (!agent.data) return null;
  const a = agent.data;

  return (
    <>
      {back}
      <PageHeader
        title={a.name}
        description={a.role_description}
        badge={
          <>
            <Badge tone="violet">{formatDepartment(a.department)}</Badge>
            <Badge tone="neutral" className="capitalize">{a.runtime_status}</Badge>
          </>
        }
      />
      <p className="-mt-4 mb-6 font-mono text-xs text-muted">
        {a.agent_key} · v{a.version}
      </p>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Model profile" value={<span className="text-lg">{a.model_profile}</span>} tone="violet" />
        <Stat label="Open tasks" value={a.open_tasks} tone="cyan" />
        <Stat label="Max iterations" value={a.max_iterations} />
        <Stat label="Timeout" value={`${a.timeout_seconds}s`} hint={`Budget ${nf.format(a.budget_tokens)} tokens`} />
      </div>

      <div className="mt-6 grid gap-4 lg:grid-cols-2">
        <Card as="section" className="p-5">
          <h2 className="text-base font-semibold">Governance</h2>
          <dl className="mt-4 space-y-3 text-sm">
            <div className="flex justify-between gap-4">
              <dt className="text-muted">Human review required</dt>
              <dd>{a.requires_review ? <Badge tone="amber">Required</Badge> : <Badge>Not required</Badge>}</dd>
            </div>
            <div className="flex justify-between gap-4">
              <dt className="text-muted">Supervisor</dt>
              <dd>
                {a.supervisor_key ? (
                  <Link href={`/agents/${encodeURIComponent(a.supervisor_key)}`} className="font-mono text-cyan hover:underline">
                    {a.supervisor_key}
                  </Link>
                ) : (
                  <span className="text-muted">None (top level)</span>
                )}
              </dd>
            </div>
          </dl>
        </Card>

        <Card as="section" className="p-5">
          <h2 className="text-base font-semibold">Allowed tools</h2>
          {a.allowed_tools.length === 0 ? (
            <p className="mt-3 text-sm text-muted">No tools granted.</p>
          ) : (
            <ul className="mt-3 flex flex-wrap gap-2">
              {a.allowed_tools.map((t, i) => (
                <li key={i}>
                  <Badge tone="violet" className="font-mono">{typeof t === "string" ? t : JSON.stringify(t)}</Badge>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      <Card as="section" className="mt-6 p-5">
        <h2 className="text-base font-semibold">Recent tasks</h2>
        {tasks.loading && !tasks.data ? (
          <p className="mt-3 text-sm text-muted">Loading…</p>
        ) : tasks.error ? (
          <p className="mt-3 text-sm text-danger">{tasks.error.message}</p>
        ) : tasks.data && tasks.data.length > 0 ? (
          <ul className="mt-3 divide-y">
            {tasks.data.map((t) => (
              <li key={t.id} className="flex flex-wrap items-center gap-3 py-3 text-sm">
                <span className="min-w-0 flex-1 truncate font-medium">{t.title}</span>
                <Badge tone="cyan" className="capitalize">{t.status.replace(/_/g, " ")}</Badge>
                <time className="text-xs text-muted" dateTime={t.created_at}>
                  {new Date(t.created_at).toLocaleString()}
                </time>
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-3 text-sm text-muted">
            No tasks yet for this agent in this workspace. Mention it in the War Room to get started.
          </p>
        )}
      </Card>
    </>
  );
}
