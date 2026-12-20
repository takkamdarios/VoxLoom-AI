import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { normalizePostMessage } from "@/lib/api";
import { LocaleProvider } from "@/lib/i18n/locale-context";
import type { Agent, WarRoomMessage } from "@/lib/types";
import { EventCard } from "./EventCard";
import { RichText } from "./RichText";
import {
  extractMentions,
  filterAgents,
  getMentionQuery,
  mergeMessages,
  railSection,
  readEvent,
  tokenizeInline,
} from "./utils";

const msg = (over: Partial<WarRoomMessage>): WarRoomMessage => ({
  id: "m1",
  conversation_id: "c1",
  author_type: "agent",
  author_user_id: null,
  author_agent_key: "radar",
  body: "",
  sequence: 1,
  mentions: [],
  task_event: null,
  created_at: "2026-01-01T10:00:00Z",
  ...over,
});

describe("safe markdown", () => {
  it("never produces HTML nodes from markup in the source", () => {
    const { container } = render(<RichText text={'<img src=x onerror="alert(1)"> **bold** `code`'} />);
    expect(container.querySelector("img")).toBeNull();
    expect(container.textContent).toContain("<img src=x");
    expect(container.querySelector("strong")?.textContent).toBe("bold");
    expect(container.querySelector("code")?.textContent).toBe("code");
  });

  it("only linkifies http(s) URLs", () => {
    const tokens = tokenizeInline("see https://example.com/a. and javascript:alert(1)");
    expect(tokens.find((t) => t.type === "link")).toMatchObject({ href: "https://example.com/a" });
    expect(tokens.filter((t) => t.type === "link")).toHaveLength(1);
  });

  it("detects mentions but not e-mail addresses", () => {
    expect(extractMentions("hi @Radar and me@atlas.io")).toEqual(["radar"]);
  });
});

describe("mention autocomplete helpers", () => {
  it("finds the active query at the caret", () => {
    expect(getMentionQuery("hello @ra", 9)).toEqual({ start: 6, query: "ra" });
    expect(getMentionQuery("hello", 5)).toBeNull();
    expect(getMentionQuery("a@b", 3)).toBeNull();
  });

  it("filters agents by key, name or department", () => {
    const agents = [
      { agent_key: "radar", name: "Radar", department: "Intelligence", sort_order: 1 },
      { agent_key: "atlas", name: "Atlas", department: "Command", sort_order: 0 },
    ] as Agent[];
    expect(filterAgents(agents, "ra").map((a) => a.agent_key)).toEqual(["radar"]);
    expect(filterAgents(agents, "").map((a) => a.agent_key)).toEqual(["atlas", "radar"]);
  });
});

describe("message merging and API shapes", () => {
  it("replaces optimistic messages once the server echoes client_message_id", () => {
    const local = msg({ id: "local:abc", author_type: "human", client_message_id: "abc", sequence: 0 });
    const server = msg({ id: "s1", author_type: "human", client_message_id: "abc", sequence: 5 });
    expect(mergeMessages([local], [server]).map((m) => m.id)).toEqual(["s1"]);
  });

  it("accepts both bare messages and { message, followups }", () => {
    const m = msg({});
    expect(normalizePostMessage(m)).toEqual({ message: m, followups: [] });
    const f = msg({ id: "m2", sequence: 2 });
    expect(normalizePostMessage({ message: m, followups: [f] })).toEqual({ message: m, followups: [f] });
  });

  it("classifies conversations tolerating missing fields", () => {
    const base = { id: "1", workspace_id: "w", title: "t", project_key: null, message_count: 0 };
    expect(railSection({ ...base, kind: "war_room" })).toBe("team");
    expect(railSection({ ...base, kind: "agent_dm" })).toBe("dm");
    expect(railSection({ ...base, kind: "project" })).toBe("project");
    expect(railSection({ ...base, kind: "war_room", archived_at: "2026-01-01" })).toBe("archived");
  });
});

describe("EventCard", () => {
  it("labels deterministic_mock events as TEST SIMULATION and hides raw JSON by default", () => {
    const m = msg({ task_event: { type: "ack", agent_key: "radar", status: "queued", mode: "deterministic_mock" } });
    expect(readEvent(m)?.isSimulation).toBe(true);
    render(
      <LocaleProvider>
        <EventCard message={m} />
      </LocaleProvider>,
    );
    expect(screen.getByText("TEST SIMULATION")).toBeTruthy();
    expect(screen.queryByText(/"deterministic_mock"/)).toBeNull();
  });
});
