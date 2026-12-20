"use client";

import { Check, Loader } from "lucide-react";
import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { BeaconLoader } from "@/components/brand/BeaconLoader";
import { Badge, Card, ErrorState, PageHeader } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { formatList, formatReplacements, parseList, parseReplacements } from "@/lib/text-lists";
import type { CreatorProfile, VocabCheck, VocabularyRules } from "@/lib/types";
import { useApiResource } from "@/lib/use-api-resource";

function Field({ id, label, hint, children }: { id: string; label: string; hint?: string; children: ReactNode }) {
  return (
    <div>
      <label htmlFor={id} className="vl-label">{label}</label>
      {children}
      {hint && <p className="mt-1.5 text-xs text-muted">{hint}</p>}
    </div>
  );
}

function SaveBar({ busy, saved, error, label }: { busy: boolean; saved: boolean; error: string | null; label: string }) {
  return (
    <div className="flex flex-wrap items-center gap-3">
      <button type="submit" className="vl-btn-primary" disabled={busy}>
        {busy && <Loader size={16} className="animate-spin" aria-hidden="true" />}
        {busy ? "Saving…" : label}
      </button>
      {saved && !busy && (
        <span className="inline-flex items-center gap-1.5 text-sm text-emerald" role="status">
          <Check size={15} aria-hidden="true" /> Saved
        </span>
      )}
      {error && (
        <span role="alert" className="text-sm text-danger">
          {error}
        </span>
      )}
    </div>
  );
}

/* ----------------------------- Creator profile ----------------------------- */

function ProfileForm({ initial, onSaved }: { initial: CreatorProfile | null; onSaved: (p: CreatorProfile) => void }) {
  const { workspaceId } = useAuth();
  const [brandName, setBrandName] = useState(initial?.brand_name ?? "");
  const [niche, setNiche] = useState(initial?.niche ?? "");
  const [goals, setGoals] = useState(initial?.goals ?? "");
  const [tone, setTone] = useState(initial?.tone ?? "");
  const [formality, setFormality] = useState(initial?.formality ?? "");
  const [language, setLanguage] = useState(initial?.language ?? "en");
  const [topics, setTopics] = useState(formatList(initial?.allowed_topics));
  const [styleNotes, setStyleNotes] = useState(initial?.style_notes ?? "");
  const [approval, setApproval] = useState(initial?.approval_required ?? true);
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!brandName.trim()) {
      setError("Brand name is required.");
      return;
    }
    setBusy(true);
    setSaved(false);
    setError(null);
    try {
      const saved = await api.saveBrandProfile(
        {
          brand_name: brandName.trim(),
          niche: niche.trim() || null,
          goals: goals.trim() || null,
          tone: tone.trim() || null,
          formality: formality.trim() || null,
          language: language.trim() || "en",
          allowed_topics: parseList(topics),
          style_notes: styleNotes.trim() || null,
          approval_required: approval,
        },
        workspaceId ?? undefined,
      );
      onSaved(saved);
      setSaved(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save profile.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-4" noValidate>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field id="brand_name" label="Brand name">
          <input id="brand_name" className="vl-input" value={brandName} onChange={(e) => setBrandName(e.target.value)} required />
        </Field>
        <Field id="niche" label="Niche">
          <input id="niche" className="vl-input" value={niche} onChange={(e) => setNiche(e.target.value)} placeholder="e.g. sustainable fashion" />
        </Field>
        <Field id="tone" label="Tone">
          <input id="tone" className="vl-input" value={tone} onChange={(e) => setTone(e.target.value)} placeholder="e.g. warm, confident" />
        </Field>
        <Field id="formality" label="Formality">
          <input id="formality" className="vl-input" value={formality} onChange={(e) => setFormality(e.target.value)} placeholder="casual / neutral / formal" />
        </Field>
        <Field id="language" label="Language">
          <input id="language" className="vl-input" value={language} onChange={(e) => setLanguage(e.target.value)} placeholder="en" />
        </Field>
        <Field id="topics" label="Allowed topics" hint="Comma or newline separated.">
          <input id="topics" className="vl-input" value={topics} onChange={(e) => setTopics(e.target.value)} />
        </Field>
      </div>
      <Field id="goals" label="Goals">
        <textarea id="goals" rows={3} className="vl-input resize-y" value={goals} onChange={(e) => setGoals(e.target.value)} />
      </Field>
      <Field id="style_notes" label="Style notes">
        <textarea id="style_notes" rows={3} className="vl-input resize-y" value={styleNotes} onChange={(e) => setStyleNotes(e.target.value)} />
      </Field>
      <label className="flex cursor-pointer items-start gap-3 rounded-xl border bg-bg/40 p-3.5">
        <input type="checkbox" className="mt-1 h-4 w-4 accent-[#10E59A]" checked={approval} onChange={(e) => setApproval(e.target.checked)} />
        <span>
          <span className="block text-sm font-medium">Require human approval</span>
          <span className="block text-xs text-muted">Agent-produced content waits for a person before anything can be published.</span>
        </span>
      </label>
      <SaveBar busy={busy} saved={saved} error={error} label="Save profile" />
    </form>
  );
}

/* ------------------------------- Vocabulary -------------------------------- */

function VocabularyForm({ initial, onSaved }: { initial: VocabularyRules | null; onSaved: (v: VocabularyRules) => void }) {
  const { workspaceId } = useAuth();
  const [forbidden, setForbidden] = useState(formatList(initial?.forbidden_words));
  const [replacements, setReplacements] = useState(formatReplacements(initial?.replacements));
  const [preferred, setPreferred] = useState(formatList(initial?.preferred_vocabulary));
  const [emoji, setEmoji] = useState(initial?.emoji_policy ?? "");
  const [hashtag, setHashtag] = useState(initial?.hashtag_policy ?? "");
  const [overrides, setOverrides] = useState(
    initial && Object.keys(initial.platform_overrides ?? {}).length ? JSON.stringify(initial.platform_overrides, null, 2) : "",
  );
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setSaved(false);
    setError(null);

    const { map, invalid } = parseReplacements(replacements);
    if (invalid.length) {
      setError(`Replacement lines must look like “old => new”: ${invalid[0]}`);
      return;
    }
    let platform_overrides: Record<string, unknown> = {};
    if (overrides.trim()) {
      try {
        const parsed: unknown = JSON.parse(overrides);
        if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) throw new Error();
        platform_overrides = parsed as Record<string, unknown>;
      } catch {
        setError("Platform overrides must be a valid JSON object.");
        return;
      }
    }

    setBusy(true);
    try {
      const result = await api.saveBrandVocabulary(
        {
          forbidden_words: parseList(forbidden),
          replacements: map,
          preferred_vocabulary: parseList(preferred),
          emoji_policy: emoji.trim() || null,
          hashtag_policy: hashtag.trim() || null,
          platform_overrides,
        },
        workspaceId ?? undefined,
      );
      onSaved(result);
      setSaved(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save vocabulary.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-4" noValidate>
      <Field id="forbidden" label="Forbidden words" hint="Comma or newline separated. Drafts containing these are flagged.">
        <textarea id="forbidden" rows={2} className="vl-input resize-y" value={forbidden} onChange={(e) => setForbidden(e.target.value)} />
      </Field>
      <Field id="replacements" label="Replacements" hint="One per line: old => new">
        <textarea id="replacements" rows={3} className="vl-input resize-y font-mono text-xs" value={replacements} onChange={(e) => setReplacements(e.target.value)} />
      </Field>
      <Field id="preferred" label="Preferred vocabulary">
        <textarea id="preferred" rows={2} className="vl-input resize-y" value={preferred} onChange={(e) => setPreferred(e.target.value)} />
      </Field>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field id="emoji" label="Emoji policy">
          <input id="emoji" className="vl-input" value={emoji} onChange={(e) => setEmoji(e.target.value)} placeholder="e.g. max 2 per post" />
        </Field>
        <Field id="hashtag" label="Hashtag policy">
          <input id="hashtag" className="vl-input" value={hashtag} onChange={(e) => setHashtag(e.target.value)} placeholder="e.g. 3–5, branded first" />
        </Field>
      </div>
      <Field id="overrides" label="Platform overrides (JSON)" hint='Optional. Example: {"tiktok": {"emoji_policy": "free"}}'>
        <textarea id="overrides" rows={3} className="vl-input resize-y font-mono text-xs" value={overrides} onChange={(e) => setOverrides(e.target.value)} />
      </Field>
      <SaveBar busy={busy} saved={saved} error={error} label="Save vocabulary" />
    </form>
  );
}

function VocabularyChecker({ disabled }: { disabled: boolean }) {
  const { workspaceId } = useAuth();
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<VocabCheck | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function run() {
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      setResult(await api.checkVocabulary(text, undefined, workspaceId ?? undefined));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Check failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-3">
      <textarea
        aria-label="Text to check"
        rows={3}
        className="vl-input resize-y"
        value={text}
        onChange={(e) => setText(e.target.value)}
        placeholder="Paste a draft caption to test against the saved vocabulary rules…"
      />
      <div className="flex flex-wrap items-center gap-3">
        <button type="button" className="vl-btn-ghost" onClick={run} disabled={busy || !text.trim() || disabled}>
          {busy ? "Checking…" : "Check text"}
        </button>
        {disabled && <span className="text-xs text-muted">Save vocabulary rules first.</span>}
        {result && (result.ok ? <Badge tone="emerald">No forbidden terms</Badge> : <Badge tone="danger">{result.hits.length} issue(s)</Badge>)}
        {error && <span role="alert" className="text-sm text-danger">{error}</span>}
      </div>
      {result && !result.ok && (
        <ul className="space-y-1.5 text-sm">
          {result.hits.map((h, i) => (
            <li key={`${h.term}-${h.start}-${i}`} className="rounded-lg border bg-bg/40 px-3 py-2">
              <span className="font-mono text-danger">{h.term}</span>
              <span className="text-muted"> at {h.start}–{h.end}</span>
              {h.replacement && <span className="text-muted"> → suggest <span className="font-mono text-emerald">{h.replacement}</span></span>}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

/* ---------------------------------- Page ----------------------------------- */

export default function BrandPage() {
  const { workspaceId } = useAuth();
  const profile = useApiResource((ws, signal) => api.brandProfile(ws, signal));
  const vocab = useApiResource((ws, signal) => api.brandVocabulary(ws, signal));
  const [profileState, setProfileState] = useState<CreatorProfile | null>(null);
  const [vocabState, setVocabState] = useState<VocabularyRules | null>(null);

  useEffect(() => setProfileState(profile.data), [profile.data]);
  useEffect(() => setVocabState(vocab.data), [vocab.data]);

  const loading = (profile.loading && !profile.data && !profile.error) || (vocab.loading && !vocab.data && !vocab.error);
  if (loading) return <BeaconLoader fullscreen label="Loading brand" />;

  return (
    <>
      <PageHeader title="Brand" description="Creator profile and vocabulary rules that every agent must follow. Each save creates a new version." />

      <div className="grid gap-6 xl:grid-cols-2">
        <Card as="section" className="p-6">
          <div className="mb-5 flex items-center justify-between">
            <h2 className="text-base font-semibold">Creator profile</h2>
            {profileState ? <Badge tone="cyan">v{profileState.version}</Badge> : <Badge>Not set</Badge>}
          </div>
          {profile.error ? (
            <ErrorState error={profile.error} onRetry={profile.reload} />
          ) : (
            <ProfileForm key={`${workspaceId}:${profile.data?.id ?? "new-profile"}`} initial={profile.data} onSaved={setProfileState} />
          )}
        </Card>

        <div className="space-y-6">
          <Card as="section" className="p-6">
            <div className="mb-5 flex items-center justify-between">
              <h2 className="text-base font-semibold">Vocabulary rules</h2>
              {vocabState ? <Badge tone="cyan">v{vocabState.version}</Badge> : <Badge>Not set</Badge>}
            </div>
            {vocab.error ? (
              <ErrorState error={vocab.error} onRetry={vocab.reload} />
            ) : (
              <VocabularyForm key={`${workspaceId}:${vocab.data?.id ?? "new-vocab"}`} initial={vocab.data} onSaved={setVocabState} />
            )}
          </Card>

          <Card as="section" className="p-6">
            <h2 className="mb-4 text-base font-semibold">Vocabulary check</h2>
            <VocabularyChecker disabled={!vocabState} />
          </Card>
        </div>
      </div>
    </>
  );
}

