import React from "react";
import { useCurrentFrame } from "remotion";
import { C, mono } from "./theme";
import { prog } from "./ui";

export type Ev = { t: number; kind: string; tool?: string; text?: string; error?: boolean };
export type Capture = { turns: { user: string; events: Ev[] }[]; source: string; target: string };

const PROMOTE = /python3 (\S*\/)?\.claude\/skills\/flagsmith-promote\/scripts\/promote\.py/g;
/** The skill defines `promote` as its script; show that name instead of the temp path. */
export const short = (s: string) => s.replace(PROMOTE, "promote").replace(/\/tmp\/capture-[^/]+\//g, "");
/** Agent replies are Markdown; the terminal shows them as plain text. */
export const plain = (s: string) => short(s).replace(/\*\*/g, "").replace(/`/g, "").split("\n").filter((l) => !l.startsWith("```"));

export const ev = (cap: Capture, turn: number, kind: string, nth = 0) => cap.turns[turn].events.filter((e) => e.kind === kind)[nth];

/** One block of the replay: what kind of line it is, its text, and the scene frame it starts at. */
export type Block = { kind: "user" | "tool" | "out" | "say" | "note"; text: string; at: number; tool?: string; error?: boolean; real?: number };

type Line = { text: string; color: string; weight?: number; bg?: string; start: number; prefix?: string; prefixColor?: string };

const wrap = (s: string, n: number): string[] => {
  if (s.length <= n) return [s];
  const out: string[] = [];
  let rest = s;
  while (rest.length > n) {
    let cut = rest.lastIndexOf(" ", n);
    if (cut < n * 0.5) cut = n;
    out.push(rest.slice(0, cut));
    rest = "   " + rest.slice(cut).trimStart();
  }
  return [...out, rest];
};

const colorOf = (l: string) => {
  if (/PASS|^applied|0 unexpected|clone deleted/.test(l)) return C.green;
  if (/REFUSED|FAILED|Exit code/.test(l)) return C.red;
  if (/APPROVAL REQUIRED|^STOP/.test(l)) return C.amber;
  if (/^\[\d+ CLI calls/.test(l) || /^next:|not copied/.test(l)) return C.muted;
  return C.text;
};

const linesOf = (blocks: Block[], cols: number): Line[] => {
  const lines: Line[] = [];
  for (const b of blocks) {
    let at = b.at;
    if (b.kind === "user") {
      wrap(b.text, cols - 2).forEach((t, i) => lines.push({ text: t, color: C.text, weight: 500, bg: `${C.primary}22`, start: at + i * 2, prefix: i ? "  " : "> ", prefixColor: C.line }));
    } else if (b.kind === "tool") {
      const label = `${b.tool}(${short(b.text)})`;
      wrap(label, cols - 2).forEach((t, i) => lines.push({ text: t, color: C.line, weight: 500, start: at + i * 3, prefix: i ? "  " : "● ", prefixColor: C.green }));
    } else if (b.kind === "note") {
      wrap(b.text, cols - 2).forEach((t, i) => lines.push({ text: t, color: C.amber, weight: 500, bg: `${C.amber}18`, start: at + i * 2, prefix: i ? "  " : "! ", prefixColor: C.amber }));
    } else {
      const raw = b.kind === "say" ? plain(b.text) : short(b.text).split("\n");
      for (const r of raw) {
        for (const t of wrap(r, cols - 4)) {
          lines.push({ text: t, color: b.kind === "say" ? C.text : b.error ? C.red : colorOf(r), start: at, prefix: "  " });
          at += 1.2;
        }
      }
      lines.push({ text: "", color: C.text, start: at });
    }
  }
  return lines;
};

/** A replay of recorded agent events: lines appear at their block's frame and the view scrolls to keep the newest in sight. */
export const Replay: React.FC<{ blocks: Block[]; cols: number; rows: number; size?: number }> = ({ blocks, cols, rows, size = 21 }) => {
  const f = useCurrentFrame();
  const lh = size * 1.5;
  const lines = linesOf(blocks, cols);
  const shown = lines.reduce((a, l) => a + prog(f, l.start, l.start + 5), 0);
  const scroll = Math.max(0, shown - rows) * lh;
  return (
    <div style={{ position: "absolute", inset: 0, padding: "18px 24px", fontFamily: mono, fontSize: size, lineHeight: `${lh}px`, whiteSpace: "pre" }}>
      <div style={{ translate: `0 ${-scroll}px` }}>
        {lines.map((l, i) => {
          const p = prog(f, l.start, l.start + 5);
          return (
            <div key={i} style={{ height: lh, opacity: p, color: l.color, fontWeight: l.weight ?? 400, background: l.bg, borderRadius: 4 }}>
              <span style={{ color: l.prefixColor }}>{l.prefix}</span>{l.text}
            </div>
          );
        })}
      </div>
    </div>
  );
};
