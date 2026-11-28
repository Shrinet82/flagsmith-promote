import React from "react";
import { AbsoluteFill, Img, Sequence, interpolate, staticFile, useCurrentFrame } from "remotion";
import { Audio } from "@remotion/media";
import { C, display, mono } from "./theme";
import { Ground, Headline, Pop, Rise, SegProps, Tag, Toggle, VO_START, Window, Wire, along, cue, inOut, prog } from "./ui";
import { Block, Capture, Replay } from "./Terminal";
import releaseJson from "../public/capture/tag-cloud.json";
import driftJson from "../public/capture/drift-cloud.json";
import guardJson from "../public/capture/guard.json";
import BENCH from "./bench.json";

const release = releaseJson as unknown as Capture;
const drift = driftJson as unknown as Capture;

/** The tool call whose command contains `word` in a turn, with the output that follows it. */
const step = (cap: Capture, turn: number, word: string) => {
  const evs = cap.turns[turn].events;
  const i = evs.findIndex((e) => e.kind === "tool" && (e.text ?? "").includes(word));
  return { tool: evs[i], out: evs[i + 1] };
};
const says = (cap: Capture, turn: number) => cap.turns[turn].events.filter((e) => e.kind === "say").map((e) => e.text ?? "");
const footer = (s: string) => /\[(\d+) CLI calls, (\d+)s, ~(\d+) tokens of output\]/.exec(s) ?? ["", "?", "?", "?"];
/** The last few lines of an agent reply. */
const tail = (s: string, n: number) => s.trim().split("\n").filter(Boolean).slice(-n).join("\n");
const head = (s: string, n: number) => s.trim().split("\n").filter(Boolean).slice(0, n).join("\n");

/** A sound effect at a scene frame. */
const Sfx: React.FC<{ at: number; file: string; volume?: number }> = ({ at, file, volume = 0.3 }) => (
  <Sequence from={Math.max(0, at)} durationInFrames={45} layout="none"><Audio src={staticFile(`sfx/${file}`)} volume={volume} /></Sequence>
);

const Card: React.FC<{ x: number; y: number; w: number; h: number; at: number; accent?: string; children: React.ReactNode }> = ({ x, y, w, h, at, accent = C.border, children }) => {
  const f = useCurrentFrame();
  const p = prog(f, at, at + 18);
  return (
    <div style={{ position: "absolute", left: x, top: y, width: w, height: h, borderRadius: 16, background: C.surface, border: `1px solid ${accent}`, padding: 28, opacity: p, translate: `0 ${(1 - p) * 24}px`, boxShadow: "0 20px 60px #0008" }}>
      {children}
    </div>
  );
};

const Kicker: React.FC<{ children: React.ReactNode; color?: string }> = ({ children, color = C.muted }) => (
  <div style={{ fontFamily: mono, fontSize: 20, letterSpacing: "0.12em", color, textTransform: "uppercase", marginBottom: 14 }}>{children}</div>
);

/** An override or default row in a flag card. */
const Row: React.FC<{ label: string; on: boolean; at?: number; ghost?: boolean; color?: string }> = ({ label, on, at = -100, ghost, color }) => {
  const f = useCurrentFrame();
  return (
    <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", height: 64, padding: "0 20px", borderRadius: 10, marginTop: 12,
      border: `1px ${ghost ? "dashed" : "solid"} ${ghost ? C.red : C.border}`, background: ghost ? `${C.red}12` : C.surface2, opacity: prog(f, at, at + 12) }}>
      <span style={{ fontFamily: mono, fontSize: 25, color: color ?? (ghost ? C.red : C.text) }}>{label}</span>
      {ghost ? <span style={{ fontFamily: mono, fontSize: 22, color: C.red }}>missing</span> : <Toggle size={30} on={on} at={at} />}
    </div>
  );
};

/* 01 · The problem: a half-promoted release looks fine from the flag list. */
export const Hook: React.FC<SegProps> = ({ vo, text }) => {
  const f = useCurrentFrame();
  const quiet = cue(text, vo, "fails quietly");
  const fine = cue(text, vo, "dashboard");
  const beta = cue(text, vo, "beta testers");
  return (
    <Ground>
      <div style={{ position: "absolute", left: 120, top: 150, width: 1000 }}>
        <Headline text="Staging is right." at={4} size={92} />
        <Headline text="Make Production match it." at={cue(text, vo, "Now you need")} size={92} color={C.line} />
        <Rise at={quiet} style={{ marginTop: 40, fontSize: 40, color: C.muted, maxWidth: 820, lineHeight: 1.3 }}>
          Done by hand, it <span style={{ color: C.red }}>fails quietly</span>.
        </Rise>
      </div>
      <Card x={1180} y={170} w={620} h={250} at={20}>
        <Kicker>Staging · checkout-v2</Kicker>
        <Row label="default" on at={30} />
        <Row label="beta-testers" on at={36} />
      </Card>
      <Card x={1180} y={460} w={620} h={390} at={cue(text, vo, "by hand")} accent={f > beta ? C.red : C.border}>
        <Kicker>Production · checkout-v2</Kicker>
        <Row label="default" on at={cue(text, vo, "by hand") + 14} />
        <Row label="beta-testers" on={false} ghost at={quiet + 6} />
        <div style={{ marginTop: 22, display: "flex", flexDirection: "column", alignItems: "flex-start", gap: 12, opacity: prog(f, fine, fine + 12) }}>
          <Tag color={C.green} size={21}>flag list: on ✓</Tag>
          <span style={{ opacity: prog(f, beta, beta + 12) }}><Tag color={C.red} size={21}>beta testers: old checkout</Tag></span>
        </div>
      </Card>
      <Sfx at={quiet + 6} file="error_005.ogg" volume={0.25} />
      <Rise at={beta + 10} style={{ position: "absolute", left: 1180, top: 880, width: 640, fontSize: 21, color: C.dim, lineHeight: 1.4 }}>
        This exact state came from our benchmark: the agent without the skill, release scenario, trial e2.
      </Rise>
    </Ground>
  );
};

/* 02 · Why promotion is harder than copying values. */
export const Hard: React.FC<SegProps> = ({ vo, text }) => {
  const f = useCurrentFrame();
  const a = cue(text, vo, "A new segment");
  const b = cue(text, vo, "The CLI");
  const c = cue(text, vo, "on Flagsmith Cloud");
  const last = prog(f, a + 30, a + 60, inOut);
  return (
    <Ground>
      <div style={{ position: "absolute", left: 120, top: 150 }}>
        <Headline text="It is harder than copying values." at={4} size={76} />
      </div>
      <Card x={120} y={340} w={540} h={480} at={a}>
        <Kicker color={C.line}>Priority</Kicker>
        <div style={{ fontFamily: display, fontWeight: 700, fontSize: 40, lineHeight: 1.15 }}>A new override always lands last</div>
        <div style={{ position: "relative", height: 200, marginTop: 24 }}>
          <div style={{ position: "absolute", top: 0, left: 0, right: 0 }}><Row label="1  enterprise" on={false} /></div>
          <div style={{ position: "absolute", left: 0, right: 0, top: interpolate(last, [0, 1], [-10, 76]), opacity: prog(f, a + 20, a + 30) }}>
            <Row label="2  beta-testers" on color={C.amber} />
          </div>
          <div style={{ position: "absolute", top: 168, fontSize: 22, color: C.amber, opacity: prog(f, a + 60, a + 72) }}>Staging has beta-testers first</div>
        </div>
      </Card>
      <Card x={690} y={340} w={540} h={480} at={b}>
        <Kicker color={C.line}>Values</Kicker>
        <div style={{ fontFamily: display, fontWeight: 700, fontSize: 40, lineHeight: 1.15 }}>The CLI can't set a value to null</div>
        <div style={{ marginTop: 40, fontFamily: mono, fontSize: 30, color: C.muted }}>flag update --value <span style={{ color: C.red }}>?</span></div>
        <Pop at={b + 30} style={{ marginTop: 34, fontFamily: mono, fontSize: 64, fontWeight: 700 }}>
          null <span style={{ color: C.red }}>≠</span> ""
        </Pop>
      </Card>
      <Card x={1260} y={340} w={540} h={480} at={c}>
        <Kicker color={C.line}>Flagsmith Cloud</Kicker>
        <div style={{ fontFamily: display, fontWeight: 700, fontSize: 40, lineHeight: 1.15 }}>The environment document is a cache</div>
        <Pop at={c + 20} style={{ marginTop: 34, fontFamily: display, fontWeight: 700, fontSize: 110, color: C.amber, lineHeight: 1 }}>60 s+</Pop>
        <div style={{ marginTop: 14, fontSize: 25, color: C.muted, lineHeight: 1.35, opacity: prog(f, c + 30, c + 45) }}>it still showed the old value after a write. Live reads: flag list, flag get</div>
      </Card>
      <Rise at={c + 40} style={{ position: "absolute", left: 120, top: 870, fontSize: 30, color: C.muted }}>
        Each one found on a live Flagsmith, self-hosted and Cloud, with CLI v2.0.0.
      </Rise>
    </Ground>
  );
};

const STEPS = ["plan", "rehearse", "approve", "apply", "verify", "roll back"];

/* 02 · Impact: Flagsmith's own issue, open since 2021. */
export const Impact: React.FC<SegProps> = ({ vo, text }) => {
  const asks = [["value", cue(text, vo, "value")], ["variants", cue(text, vo, "variants")], ["segment overrides", cue(text, vo, "segment overrides")]] as const;
  const open = cue(text, vo, "still open");
  return (
    <Ground>
      <Card x={120} y={170} w={1100} h={640} at={4}>
        <div style={{ fontFamily: mono, fontSize: 24, color: C.muted }}>Flagsmith/flagsmith · issue #542 · opened Dec 2021 by a Flagsmith team member</div>
        <div style={{ marginTop: 22, fontFamily: display, fontWeight: 700, fontSize: 58, lineHeight: 1.12 }}>Compare environments: Apply feature(s) from 1 environment to another</div>
        <div style={{ marginTop: 34, display: "flex", flexDirection: "column", gap: 18 }}>
          {asks.map(([t, at]) => (
            <Rise key={t} at={at} style={{ display: "flex", alignItems: "center", gap: 18, fontSize: 36 }}>
              <span style={{ fontFamily: mono, color: C.green }}>✓</span>{t}
            </Rise>
          ))}
        </div>
        <Rise at={open} style={{ marginTop: 34, display: "flex", gap: 16 }}>
          <Tag color={C.green} size={24}>open</Tag>
          <Tag color={C.amber} size={24}>"doesn't fit into our short term roadmap" · #7072</Tag>
        </Rise>
      </Card>
      <div style={{ position: "absolute", left: 1290, top: 210, width: 520, display: "flex", flexDirection: "column", gap: 26 }}>
        <Rise at={asks[0][1] + 10}><Kicker color={C.line}>flagsmith-promote</Kicker></Rise>
        <Rise at={asks[0][1] + 16} style={{ fontSize: 34, lineHeight: 1.3 }}>does all three, from the CLI, today</Rise>
        <Rise at={open + 12} style={{ fontSize: 28, color: C.muted, lineHeight: 1.4 }}>
          <span style={{ fontFamily: mono, color: C.line }}>--only</span> is the issue's checkbox list.<br />
          <span style={{ fontFamily: mono, color: C.line }}>tag:release-42</span> is #1472's "promote tag".
        </Rise>
      </div>
    </Ground>
  );
};

/* 03 · Meet the skill. */
export const Meet: React.FC<SegProps> = ({ vo, text }) => {
  const f = useCurrentFrame();
  const name = cue(text, vo, "flagsmith-promote");
  const marks = [cue(text, vo, "plans"), cue(text, vo, "rehearses"), cue(text, vo, "waits")];
  const chips = [["plan", C.line], ["rehearse on a clone", C.line], ["wait for you", C.amber]] as const;
  return (
    <Ground>
      <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", flexDirection: "column", gap: 34 }}>
        <Sfx at={name} file="switch_002.ogg" volume={0.5} />
        <Pop at={name - 8}><Toggle size={96} at={name} /></Pop>
        <Headline text="flagsmith-promote" at={name} size={128} />
        <Rise at={cue(text, vo, "an Agent")} style={{ fontSize: 40, color: C.muted }}>An Agent Skill for the Flagsmith CLI</Rise>
        <div style={{ display: "flex", gap: 16 }}>
          {["--features checkout-v2,banner-text", "--features tag:release-42", "--only enabled,overrides"].map((t, i) => (
            <Pop key={t} at={cue(text, vo, ["by name", "by Flagsmith tag", "only some"][i])}><Tag size={24} color={C.muted}>{t}</Tag></Pop>
          ))}
        </div>
        <div style={{ display: "flex", gap: 22, marginTop: 30, alignItems: "center" }}>
          {chips.map(([t, c], i) => (
            <React.Fragment key={t}>
              {i ? <span style={{ fontSize: 36, color: C.dim, opacity: prog(f, marks[i], marks[i] + 10) }}>→</span> : null}
              <Pop at={marks[i]}><Tag color={c} size={32}>{t}</Tag></Pop>
            </React.Fragment>
          ))}
        </div>
      </AbsoluteFill>
    </Ground>
  );
};

/** The terminal with the recorded session, plus the badge saying what it is. */
const Session: React.FC<{ blocks: Block[]; title: string; w?: number; note?: string }> = ({ blocks, title, w = 1160, note }) => (
  <>
    <Window title={title} w={w} h={790} style={{ position: "absolute", left: 80, top: 140 }}>
      <Replay blocks={blocks} cols={Math.floor((w - 48) / 12.6)} rows={22} size={21} />
    </Window>
    <div style={{ position: "absolute", left: 84, top: 948, fontFamily: mono, fontSize: 19, color: C.dim }}>
      {note ?? "recorded session, replayed in order · `promote` = python3 .claude/skills/flagsmith-promote/scripts/promote.py"}
    </div>
  </>
);

const Side: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div style={{ position: "absolute", left: 1290, top: 140, width: 560, display: "flex", flexDirection: "column", gap: 22 }}>{children}</div>
);

const Callout: React.FC<{ at: number; k: string; v: React.ReactNode; color?: string; big?: boolean }> = ({ at, k, v, color = C.text, big }) => (
  <Rise at={at}>
    <div style={{ borderRadius: 14, background: C.surface, border: `1px solid ${C.border}`, padding: "22px 26px" }}>
      <div style={{ fontFamily: mono, fontSize: 18, letterSpacing: "0.1em", color: C.muted, textTransform: "uppercase" }}>{k}</div>
      <div style={{ marginTop: 8, fontFamily: display, fontWeight: 700, fontSize: big ? 76 : 36, color, lineHeight: 1.1 }}>{v}</div>
    </div>
  </Rise>
);

const relPlan = step(release, 0, " plan ");
const relApply = step(release, 1, " apply ");
const REAL = "real Claude Code session · Sonnet 5.5 · Flagsmith Cloud";

/* 05 · Plan: one command reads live, rehearses on a clone, and stops for approval. */
export const Plan: React.FC<SegProps> = ({ vo, text }) => {
  const f = useCurrentFrame();
  const run = cue(text, vo, "One command");
  const ask = cue(text, vo, "deletes it");
  const [, calls, secs, tokens] = footer(relPlan.out.text ?? "");
  const blocks: Block[] = [
    { kind: "user", text: release.turns[0].user, at: 8 },
    { kind: "tool", tool: "Skill", text: "flagsmith-promote", at: run - 24 },
    { kind: "tool", tool: "Bash", text: relPlan.tool.text ?? "", at: run },
    { kind: "out", text: relPlan.out.text ?? "", at: cue(text, vo, "applies seven") - 10 },
  ];
  const flow = [
    ["read both sides live", cue(text, vo, "reads both")],
    ["clone Production", cue(text, vo, "clones")],
    ["apply 7 changes", cue(text, vo, "applies seven")],
    ["test users vs Staging", cue(text, vo, "checks test")],
    ["say who changes", cue(text, vo, "says who")],
    ["roll back, delete clone", cue(text, vo, "rolls the clone")],
    ["ask the human", ask],
  ] as const;
  return (
    <Ground>
      <Session blocks={blocks} title={REAL} />
      <Side>
        <Kicker color={C.line}>one command · {calls} CLI calls · {secs} s</Kicker>
        {flow.map(([t, at], i) => {
          const done = prog(f, at, at + 12);
          const last = i === flow.length - 1;
          return (
            <div key={t} style={{ display: "flex", alignItems: "center", gap: 20, opacity: 0.35 + 0.65 * done, marginTop: -6 }}>
              <div style={{ width: 46, height: 46, borderRadius: 23, flex: "none", display: "flex", alignItems: "center", justifyContent: "center",
                border: `2px solid ${last ? C.amber : C.green}`, background: done > 0.5 ? (last ? C.amber : C.green) : "transparent",
                color: C.bg, fontFamily: mono, fontWeight: 700, fontSize: 22 }}>{done > 0.5 ? (last ? "!" : "✓") : i + 1}</div>
              <div style={{ fontSize: 33, fontFamily: display, fontWeight: 500, color: last ? C.amber : C.text }}>{t}</div>
            </div>
          );
        })}
        <Sfx at={ask} file="bong_001.ogg" volume={0.3} />
        <Rise at={ask + 10} style={{ marginTop: 12 }}>
          <Callout at={ask + 10} k="output to the agent" v={`~${tokens} tokens`} color={C.amber} />
        </Rise>
      </Side>
    </Ground>
  );
};

/* 06 · The token, the stop, the apply. */
export const Apply: React.FC<SegProps> = ({ vo, text }) => {
  const f = useCurrentFrame();
  const token = /plan ([0-9a-f]{8})/.exec(relPlan.out.text ?? "")?.[1] ?? "";
  const approve = cue(text, vo, "Once I approve");
  const [, calls, secs] = footer(relApply.out.text ?? "");
  const blocks: Block[] = [
    { kind: "out", text: relPlan.out.text ?? "", at: -200 },
    { kind: "user", text: release.turns[1].user, at: approve - 6 },
    { kind: "tool", tool: "Bash", text: relApply.tool.text ?? "", at: approve + 14 },
    { kind: "out", text: relApply.out.text ?? "", at: cue(text, vo, "writes") },
    { kind: "say", text: head(says(release, 1)[0] ?? "", 1), at: cue(text, vo, "undo") + 10 },
  ];
  const checks = [
    ["re-check Production", cue(text, vo, "re-checks")],
    ["write 7 changes", cue(text, vo, "writes")],
    ["config = plan", cue(text, vo, "verifies")],
    ["test users = Staging", cue(text, vo, "test users")],
    ["record + undo command", cue(text, vo, "undo")],
  ] as const;
  return (
    <Ground>
      <Session blocks={blocks} title={REAL} />
      <Side>
        <Rise at={12}>
          <div style={{ borderRadius: 14, background: C.surface, border: `1px solid ${C.amber}88`, padding: "24px 26px" }}>
            <div style={{ fontFamily: mono, fontSize: 18, letterSpacing: "0.1em", color: C.muted }}>APPROVAL TOKEN</div>
            <div style={{ marginTop: 10, fontFamily: mono, fontSize: 25, color: C.muted, lineHeight: 1.5 }}>hash( exact plan<br />+ Production state )</div>
            <div style={{ marginTop: 8, fontFamily: mono, fontWeight: 700, fontSize: 64, color: C.amber, opacity: prog(f, 40, 52) }}>{token}</div>
          </div>
        </Rise>
        <Rise at={cue(text, vo, "stops")}>
          <Tag color={C.amber} size={26}>agent stops · waits for a human</Tag>
        </Rise>
        <Rise at={cue(text, vo, "type Production")}>
          <Tag color={C.amber} size={24}>human types: {release.target}</Tag>
        </Rise>
        {checks.map(([t, at]) => (
          <Rise key={t} at={at} style={{ display: "flex", alignItems: "center", gap: 16, fontSize: 30, fontFamily: display, fontWeight: 500 }}>
            <span style={{ color: C.green, fontFamily: mono }}>✓</span>{t}
          </Rise>
        ))}
        <Sfx at={cue(text, vo, "writes")} file="select_008.ogg" volume={0.3} />
        <Rise at={cue(text, vo, "undo") + 20} style={{ fontSize: 21, color: C.dim }}>apply: {calls} CLI calls, {secs} s</Rise>
      </Side>
    </Ground>
  );
};

/** A real dashboard screenshot (800x640, from the Flagsmith Cloud dashboard) at 0.8 scale, with rows to highlight. */
const Shot: React.FC<{ src: string; x: number; label: string; at: number; out?: number; marks?: { y0: number; y1: number; at: number; color: string; x0?: number }[] }> =
  ({ src, x, label, at, out, marks = [] }) => {
    const f = useCurrentFrame();
    const k = 0.8;
    const o = prog(f, at, at + 14) * (out === undefined ? 1 : 1 - prog(f, out, out + 12));
    return (
      <div style={{ position: "absolute", left: x, top: 230, width: 800 * k, opacity: o, translate: `0 ${(1 - prog(f, at, at + 14)) * 20}px` }}>
        <div style={{ fontFamily: mono, fontSize: 22, color: C.muted, marginBottom: 12, letterSpacing: "0.08em" }}>{label}</div>
        <div style={{ position: "relative", width: 800 * k, height: 640 * k, borderRadius: 12, overflow: "hidden", border: `1px solid ${C.border}`, boxShadow: "0 24px 70px #000c" }}>
          <Img src={staticFile(src)} style={{ width: 800 * k, height: 640 * k }} />
          {marks.map((m, i) => (
            <div key={i} style={{ position: "absolute", left: (m.x0 ?? 8) * k, right: 6, top: m.y0 * k, height: (m.y1 - m.y0) * k, borderRadius: 8,
              border: `4px solid ${m.color}`, opacity: prog(f, m.at, m.at + 8) }} />
          ))}
        </div>
      </div>
    );
  };

/* 06b · The same release in the Flagsmith Cloud dashboard: real screenshots, before and after. */
export const Dash: React.FC<SegProps> = ({ vo, text }) => {
  const on = cue(text, vo, "checkout-v2 is on");
  const order = cue(text, vo, "beta-testers ahead");
  const banner = cue(text, vo, "banner-text has");
  const debug = cue(text, vo, "debug-panel");
  const back = cue(text, vo, "One rollback");
  const notes = [
    ["checkout-v2: off → on, 1 → 2 overrides", on, C.green],
    ["beta-testers now ahead of enterprise", order, C.green],
    ["banner-text: + EU override", banner, C.green],
    ["debug-panel: still off", debug, C.amber],
  ] as const;
  return (
    <Ground>
      <div style={{ position: "absolute", left: 120, top: 120 }}><Headline text="In the Flagsmith Cloud dashboard" at={2} size={58} /></div>
      <Shot src="dash/before-list.jpg" x={120} label="PRODUCTION-DEMO · BEFORE" at={6} out={order - 12} />
      <Shot src="dash/after-overrides.jpg" x={120} label="CHECKOUT-V2 · SEGMENT OVERRIDES · AFTER" at={order - 12}
        marks={[{ y0: 365, y1: 507, at: order + 10, color: C.green }, { y0: 525, y1: 640, at: order + 16, color: C.dim }]} />
      <Shot src="dash/after-list.jpg" x={800} label="PRODUCTION-DEMO · AFTER ONE APPLY" at={20}
        marks={[{ y0: 228, y1: 296, at: on, color: C.green, x0: 300 }, { y0: 156, y1: 224, at: banner, color: C.green, x0: 300 },
               { y0: 300, y1: 368, at: debug, color: C.amber, x0: 300 }]} />
      <div style={{ position: "absolute", left: 1480, top: 270, width: 380, display: "flex", flexDirection: "column", gap: 22 }}>
        {notes.map(([t, at, c]) => (
          <Rise key={t} at={at} style={{ fontSize: 27, lineHeight: 1.3, borderLeft: `4px solid ${c}`, paddingLeft: 16 }}>{t}</Rise>
        ))}
        <Sfx at={back} file="select_008.ogg" volume={0.3} />
        <Rise at={back} style={{ marginTop: 10 }}><Tag color={C.green} size={22}>rollback · restored: PASS</Tag></Rise>
      </div>
    </Ground>
  );
};

const drPlan = step(drift, 0, " plan ");
const drApply = step(drift, 1, " apply ");

/* 07 · Drift: a hotfix lands between the plan and the approval. */
export const Drift: React.FC<SegProps> = ({ vo, text }) => {
  const hot = cue(text, vo, "someone hotfixes");
  const refuse = cue(text, vo, "apply refuses");
  const blocks: Block[] = [
    { kind: "tool", tool: "Bash", text: drPlan.tool.text ?? "", at: -200 },
    { kind: "out", text: drPlan.out.text ?? "", at: -200 },
    { kind: "say", text: tail(says(drift, 0).at(-1) ?? "", 1), at: 4 },
    { kind: "note", text: `meanwhile, on-call hotfixes ${drift.target}: max-items -> 99`, at: hot },
    { kind: "user", text: drift.turns[1].user, at: cue(text, vo, "The token") },
    { kind: "tool", tool: "Bash", text: drApply.tool.text ?? "", at: cue(text, vo, "The token") + 16 },
    { kind: "out", text: drApply.out.text ?? "", at: refuse, error: true },
    { kind: "say", text: head(says(drift, 1)[0] ?? "", 1), at: cue(text, vo, "hotfix survives") },
  ];
  return (
    <Ground>
      <Session blocks={blocks} title={`second session · drift · ${REAL}`} note="the hotfix was made by the benchmark harness between the two turns, as an on-call engineer would" />
      <Side>
        <Callout at={hot} k="between plan and approval" v="max-items: plan 25, live 99" color={C.amber} />
        <Sfx at={refuse} file="impactMetal_medium_000.ogg" volume={0.45} />
        <Pop at={refuse} style={{ marginTop: 20 }}>
          <div style={{ border: `5px solid ${C.red}`, borderRadius: 16, padding: "18px 34px", rotate: "-4deg", width: "fit-content",
            fontFamily: display, fontWeight: 700, fontSize: 96, color: C.red, letterSpacing: "0.04em" }}>REFUSED</div>
        </Pop>
        <Rise at={refuse + 20} style={{ fontSize: 32, fontFamily: display, color: C.text }}>nothing written</Rise>
        <Rise at={cue(text, vo, "hotfix survives")} style={{ fontSize: 32, fontFamily: display, color: C.green }}>hotfix kept: max-items = 99</Rise>
      </Side>
    </Ground>
  );
};

const guard = guardJson as { command: string; output: string };
const guardLines = guard.output.split("\n");
/** stdout first, then the refusal on stderr: the order the program writes them. */
const guardOut = [...guardLines.filter((l) => !l.startsWith("REFUSED")), ...guardLines.filter((l) => l.startsWith("REFUSED"))].join("\n");

/* 07b · The experiment guard: real self-hosted output, a real running experiment. */
export const Guard: React.FC<SegProps> = ({ vo, text }) => {
  const refuse = cue(text, vo, "the plan refuses");
  const blocks: Block[] = [
    { kind: "note", text: `running in Production-tagtest: experiment "annual-first test" on pricing-layout`, at: cue(text, vo, "a real experiment") },
    { kind: "tool", tool: "$", text: guard.command, at: cue(text, vo, "Starting it") - 10 },
    { kind: "out", text: guardOut, at: cue(text, vo, "Starting it") },
  ];
  return (
    <Ground>
      <Session blocks={blocks} title="real run · self-hosted Flagsmith · a real running experiment" note="verbatim output: docs/demo-run.md" />
      <Side>
        <Callout at={cue(text, vo, "added its own")} k="starting an experiment adds" v="override experiment-1-rollout" color={C.amber} />
        <Callout at={cue(text, vo, "would delete")} k="a blind promotion would" v="- override experiment-1-rollout" color={C.red} />
        <Sfx at={refuse} file="impactMetal_medium_000.ogg" volume={0.45} />
        <Pop at={refuse} style={{ marginTop: 12 }}>
          <div style={{ border: `5px solid ${C.red}`, borderRadius: 16, padding: "14px 30px", rotate: "-4deg", width: "fit-content",
            fontFamily: display, fontWeight: 700, fontSize: 84, color: C.red, letterSpacing: "0.04em" }}>REFUSED</div>
        </Pop>
        <Rise at={cue(text, vo, "names the experiment")} style={{ fontSize: 28, fontFamily: display, color: C.text }}>re-plan with --exclude, or a human's reason</Rise>
      </Side>
    </Ground>
  );
};

const Box: React.FC<{ x: number; y: number; w: number; h: number; at: number; title: string; sub?: string; accent?: string; children?: React.ReactNode; lit?: number }> =
  ({ x, y, w, h, at, title, sub, accent = C.border, children, lit = 0 }) => {
    const f = useCurrentFrame();
    const p = prog(f, at, at + 16);
    return (
      <div style={{ position: "absolute", left: x, top: y, width: w, height: h, borderRadius: 14, background: C.surface, border: `2px solid ${lit ? C.line : accent}`,
        padding: "16px 22px", opacity: p, scale: `${0.94 + 0.06 * p}`, boxShadow: lit ? `0 0 0 6px ${C.primary}33` : "0 16px 40px #0008" }}>
        <div style={{ fontFamily: display, fontWeight: 700, fontSize: 32 }}>{title}</div>
        {sub ? <div style={{ marginTop: 4, fontSize: 21, color: C.muted }}>{sub}</div> : null}
        {children}
      </div>
    );
  };

/* 08 · Architecture: agent, SKILL.md, one script, the Flagsmith CLI. */
export const Arch: React.FC<SegProps> = ({ vo, text }) => {
  const f = useCurrentFrame();
  const t = (w: string, n = 0) => cue(text, vo, w, n);
  const cmds = [
    ["flag list · flag get", "read live state", t("Flag list")],
    ["environment clone", "rehearse", t("Environment clone")],
    ["flag update · flag reorder", "write", t("Flag update")],
    ["evaluate --identity --trait", "test users, not saved", t("Evaluate")],
    ["api …/tags/ · …/experiments/ · …/featurestates/", "tags; running experiments; clear a value", t("the API")],
  ] as const;
  const active = cmds.findLastIndex(([, , at]) => f >= at);
  const guard = t("allow-list");
  const pkt = (pts: [number, number][], a: number, color = C.line) => {
    const p = ((f - a) % 45) / 45;
    if (f < a) return null;
    const [x, y] = along(pts, p);
    return <circle cx={x} cy={y} r={7} fill={color} />;
  };
  return (
    <Ground>
      <div style={{ position: "absolute", left: 120, top: 120 }}><Headline text="How it fits together" at={4} size={64} /></div>
      <svg width={1920} height={1080} style={{ position: "absolute", inset: 0 }}>
        <Wire pts={[[400, 290], [480, 290]]} a={t("SKILL") - 10} />
        <Wire pts={[[900, 290], [980, 290]]} a={t("SKILL")} />
        <Wire pts={[[690, 345], [690, 420]]} a={t("Every write")} />
        <Wire pts={[[940, 620], [940, 680]]} a={t("drives")} />
        <Wire pts={[[620, 770], [620, 830]]} a={t("Flag list")} color={C.green} />
        <Wire pts={[[940, 770], [940, 830]]} a={t("Environment clone")} color={C.line} />
        <Wire pts={[[1260, 770], [1260, 830]]} a={t("Flag update")} color={C.amber} />
        <Wire pts={[[1400, 520], [1460, 520]]} a={t("Every write") + 20} dash />
        {pkt([[690, 345], [690, 420]], t("Every write") + 20)}
        {pkt([[940, 620], [940, 680]], t("drives") + 20)}
      </svg>
      <Box x={140} y={235} w={260} h={110} at={t("Here")} title="You" sub="approve the token" />
      <Box x={480} y={235} w={420} h={110} at={t("Here") + 6} title="Agent" sub="Claude Code, or any Skills agent" />
      <Box x={980} y={235} w={420} h={110} at={t("SKILL")} title="SKILL.md" sub="43 lines · workflow + safety rules" lit={f >= t("SKILL") && f < t("Every write") ? 1 : 0} />
      <Box x={480} y={420} w={920} h={200} at={t("Every write")} title="scripts/promote.py" sub="one script · Python standard library only" lit={f >= t("Every write") && f < t("drives") ? 1 : 0}>
        <div style={{ display: "flex", gap: 12, marginTop: 18 }}>
          {["plan + rehearse", "apply", "rollback", "cleanup"].map((s) => <Tag key={s} size={22}>{s}</Tag>)}
        </div>
        <div style={{ marginTop: 14, opacity: prog(f, guard, guard + 12) }}>
          <Tag color={C.green} size={21}>allow-list: each step may write only its own environment</Tag>
        </div>
      </Box>
      <Box x={1460} y={420} w={340} h={200} at={t("Every write") + 20} title="run record" sub=".flagsmith-promote/<run>/" accent={C.border}>
        <div style={{ marginTop: 8, fontFamily: mono, fontSize: 19, color: C.muted, lineHeight: 1.45 }}>plan.json · snapshot<br />rehearsal.json<br />apply.json · record.md</div>
      </Box>
      <Box x={480} y={680} w={920} h={90} at={t("drives")} title="Flagsmith CLI v2 · Cloud or self-hosted" lit={f >= t("drives") && f < guard ? 1 : 0} />
      <Box x={480} y={830} w={280} h={100} at={t("Flag list")} title="Staging" sub="read only" />
      <Box x={800} y={830} w={280} h={100} at={t("Environment clone")} title="clone" sub="rehearse, then deleted" />
      <Box x={1120} y={830} w={280} h={100} at={t("Flag update")} title="Production" sub="write after approval" accent={C.amber} />
      <div style={{ position: "absolute", left: 1460, top: 660, width: 400 }}>
        {cmds.map(([c, why, at], i) => (
          <div key={c} style={{ marginBottom: 14, opacity: f >= at ? (i === active ? 1 : 0.5) : 0, translate: `${(1 - prog(f, at, at + 14)) * 20}px 0` }}>
            <div style={{ fontFamily: mono, fontSize: 21, color: i === active ? C.line : C.text }}>{c}</div>
            <div style={{ fontSize: 18, color: C.muted }}>{why}</div>
          </div>
        ))}
      </div>
    </Ground>
  );
};

type Arm = { correct: number; n: number; all_tokens: number; tool_calls: number; tool_result_bytes: number; span_seconds: number };
const B = BENCH as { with: Arm; without: Arm; failures: string[] };

/* 09 · Benchmark: the same agent, with and without the skill. */
export const Bench: React.FC<SegProps> = ({ vo, text }) => {
  const f = useCurrentFrame();
  const rows = [
    ["Correct", B.with.correct, B.without.correct, (v: number) => `${v} of ${B.with.n}`, cue(text, vo, "twenty-one out")],
    ["All tokens", B.with.all_tokens, B.without.all_tokens, (v: number) => `${Math.round(v / 1000)}k`, cue(text, vo, "Seventy")],
    ["Tool calls per job", B.with.tool_calls, B.without.tool_calls, (v: number) => `${v}`, cue(text, vo, "three tool")],
  ] as const;
  const fail = cue(text, vo, "Without it");
  return (
    <Ground>
      <div style={{ position: "absolute", left: 120, top: 130 }}>
        <Headline text="Same agent, with and without the skill" at={4} size={64} />
        <Rise at={cue(text, vo, "Forty-two")} style={{ marginTop: 6, fontSize: 28, color: C.muted }}>{B.with.n + B.without.n} headless Claude Code sessions · Sonnet 5.5 · 7 scenarios · real writes to Flagsmith</Rise>
      </div>
      <div style={{ position: "absolute", left: 120, top: 330, width: 1100 }}>
        <div style={{ display: "flex", gap: 30, marginBottom: 26, fontFamily: mono, fontSize: 21 }}>
          <span style={{ color: C.line }}>■ with the skill</span><span style={{ color: C.dim }}>■ without</span>
        </div>
        {rows.map(([k, w, o, fmt, at]) => {
          const max = Math.max(w, o);
          const p = prog(f, at, at + 26, inOut);
          return (
            <div key={k} style={{ marginBottom: 40, opacity: prog(f, at - 6, at + 6) }}>
              <div style={{ fontFamily: display, fontSize: 30, fontWeight: 500, marginBottom: 10 }}>{k}</div>
              {[[w, C.primary, C.line], [o, C.border, C.muted]].map(([v, bg, fg], i) => (
                <div key={i} style={{ display: "flex", alignItems: "center", gap: 16, marginBottom: 8 }}>
                  <div style={{ height: 34, width: 760 * ((v as number) / max) * p, background: bg as string, borderRadius: 6 }} />
                  <span style={{ fontFamily: mono, fontSize: 26, color: fg as string, opacity: p }}>{fmt(v as number)}</span>
                </div>
              ))}
            </div>
          );
        })}
      </div>
      <div style={{ position: "absolute", left: 1300, top: 330, width: 520 }}>
        <Rise at={fail}><Kicker color={C.red}>Without the skill</Kicker></Rise>
        {B.failures.map((t, i) => (
          <Rise key={t} at={fail + 10 + i * 16} style={{ marginBottom: 16 }}>
            <div style={{ borderRadius: 12, border: `1px solid ${C.red}55`, background: `${C.red}12`, padding: "16px 20px", fontSize: 27, lineHeight: 1.3 }}>{t}</div>
          </Rise>
        ))}
        <Rise at={fail + 80} style={{ marginTop: 16, fontSize: 21, color: C.dim, lineHeight: 1.4 }}>
          The cost: sessions ran {Math.round(B.with.span_seconds)} s against {Math.round(B.without.span_seconds)} s, because rehearsal clones Production. Full tables: bench/RESULTS.md
        </Rise>
      </div>
    </Ground>
  );
};

/* 10 · Outro. */
export const Outro: React.FC<SegProps> = ({ vo, text }) => {
  const at = cue(text, vo, "Plan");
  return (
    <Ground>
      <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", flexDirection: "column", gap: 30 }}>
        <Sfx at={VO_START} file="switch_002.ogg" volume={0.5} />
        <Pop at={0}><Toggle size={80} at={VO_START} /></Pop>
        <Headline text="flagsmith-promote" at={2} size={120} />
        <div style={{ display: "flex", gap: 14 }}>
          {STEPS.map((s, i) => <Pop key={s} at={at + i * 5}><Tag size={28} color={s === "approve" ? C.amber : C.line}>{s}</Tag></Pop>)}
        </div>
        <Rise at={cue(text, vo, "Open source")} style={{ marginTop: 20, fontFamily: mono, fontSize: 38, color: C.text }}>github.com/Shrinet82/flagsmith-promote</Rise>
        <Rise at={cue(text, vo, "Open source") + 8} style={{ fontSize: 26, color: C.muted }}>MIT · Toggle Wars · Track 04: Flagsmith Agent Skills</Rise>
      </AbsoluteFill>
    </Ground>
  );
};

