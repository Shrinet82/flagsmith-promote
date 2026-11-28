import React from "react";
import { AbsoluteFill, Easing, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { C, display, fontFamily, mono } from "./theme";

export const ease = Easing.bezier(0.16, 1, 0.3, 1);
export const inOut = Easing.bezier(0.65, 0, 0.35, 1);
export const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

/** 0..1 eased progress between frames a and b. */
export const prog = (f: number, a: number, b: number, e = ease) => interpolate(f, [a, b], [0, 1], { ...clamp, easing: e });

/** Narration starts VO_START frames into each scene. */
export const VO_START = 10;
/** Frame at which a word is spoken in a narration line, estimated by character position. */
export const cue = (text: string, dur: number, word: string, nth = 0) => {
  let i = -1;
  for (let k = 0; k <= nth; k++) i = text.indexOf(word, i + 1);
  return Math.round(VO_START + (Math.max(0, i) / text.length) * dur * 30);
};

export type SegProps = { d: number; vo: number; text: string };

export const Rise: React.FC<{ at?: number; dist?: number; children: React.ReactNode; style?: React.CSSProperties }> = ({ at = 0, dist = 28, children, style }) => {
  const f = useCurrentFrame();
  const p = prog(f, at, at + 20);
  return <div style={{ opacity: p, translate: `0 ${(1 - p) * dist}px`, ...style }}>{children}</div>;
};

export const Pop: React.FC<{ at?: number; children: React.ReactNode; style?: React.CSSProperties }> = ({ at = 0, children, style }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const s = spring({ frame: f - at, fps, config: { damping: 15, stiffness: 180 } });
  return <div style={{ scale: `${interpolate(s, [0, 1], [0.8, 1])}`, opacity: interpolate(f, [at, at + 6], [0, 1], clamp), ...style }}>{children}</div>;
};

/** Headline that reveals word by word from below a mask. */
export const Headline: React.FC<{ text: string; at?: number; size?: number; color?: string; style?: React.CSSProperties }> = ({ text, at = 0, size = 84, color = C.text, style }) => {
  const f = useCurrentFrame();
  return (
    <div style={{ fontFamily: display, fontWeight: 700, fontSize: size, lineHeight: 1.05, letterSpacing: "-0.03em", color, display: "flex", flexWrap: "wrap", columnGap: size * 0.24, ...style }}>
      {text.split(" ").map((w, i) => {
        const p = prog(f, at + i * 3, at + i * 3 + 16);
        return (
          <span key={i} style={{ display: "inline-block", overflow: "hidden", paddingBottom: size * 0.1 }}>
            <span style={{ display: "inline-block", translate: `0 ${(1 - p) * 110}%` }}>{w}</span>
          </span>
        );
      })}
    </div>
  );
};

/** Flat ink with a faint grid and a vignette. */
export const Ground: React.FC<{ children?: React.ReactNode }> = ({ children }) => {
  const f = useCurrentFrame();
  const drift = (f * 0.12) % 80;
  return (
    <AbsoluteFill style={{ background: C.bg, fontFamily, color: C.text }}>
      <AbsoluteFill style={{ backgroundImage: `linear-gradient(${C.text}07 1px, transparent 1px), linear-gradient(90deg, ${C.text}07 1px, transparent 1px)`, backgroundSize: "80px 80px", backgroundPosition: `${drift}px ${drift}px` }} />
      <AbsoluteFill style={{ background: "radial-gradient(ellipse at 50% 45%, transparent 45%, #000000b0 100%)" }} />
      {children}
    </AbsoluteFill>
  );
};

/** The mark: a toggle whose knob slides from off to on between frames at and at+12. */
export const Toggle: React.FC<{ size?: number; at?: number; on?: boolean; color?: string }> = ({ size = 40, at = -100, on = true, color = C.green }) => {
  const f = useCurrentFrame();
  const p = on ? prog(f, at, at + 12, inOut) : 0;
  const w = size * 1.8;
  return (
    <div style={{ width: w, height: size, borderRadius: size, background: p > 0.5 ? color : C.border, position: "relative", flex: "none" }}>
      <div style={{ position: "absolute", top: size * 0.12, left: size * 0.12 + p * (w - size), width: size * 0.76, height: size * 0.76, borderRadius: size, background: C.text }} />
    </div>
  );
};

/** A terminal-style window frame with a title bar. */
export const Window: React.FC<{ title?: string; w: number; h: number; children: React.ReactNode; style?: React.CSSProperties; accent?: string }> = ({ title, w, h, children, style, accent }) => (
  <div style={{ width: w, height: h, borderRadius: 14, background: C.surface, border: `1px solid ${accent ?? C.border}`, overflow: "hidden", boxShadow: "0 30px 80px #000c", display: "flex", flexDirection: "column", ...style }}>
    <div style={{ height: 44, flex: "none", display: "flex", alignItems: "center", gap: 10, padding: "0 18px", borderBottom: `1px solid ${C.border}`, background: C.surface2 }}>
      {[C.dim, C.dim, C.dim].map((c, i) => <span key={i} style={{ width: 12, height: 12, borderRadius: 6, background: c }} />)}
      <span style={{ marginLeft: 12, fontFamily: mono, fontSize: 17, color: C.muted }}>{title}</span>
    </div>
    <div style={{ position: "relative", flex: 1, overflow: "hidden" }}>{children}</div>
  </div>
);

export const Tag: React.FC<{ children: React.ReactNode; color?: string; size?: number; solid?: boolean; style?: React.CSSProperties }> = ({ children, color = C.line, size = 22, solid, style }) => (
  <span style={{ display: "inline-flex", alignItems: "center", gap: 8, fontFamily: mono, fontSize: size, padding: `${size * 0.25}px ${size * 0.6}px`, borderRadius: 8,
    background: solid ? color : `${color}1f`, color: solid ? C.bg : color, border: `1px solid ${color}66`, fontWeight: 500, whiteSpace: "nowrap", ...style }}>{children}</span>
);

/** Moves along a polyline as p goes 0..1. */
export const along = (pts: [number, number][], p: number): [number, number] => {
  const seg = pts.slice(1).map((q, i) => Math.hypot(q[0] - pts[i][0], q[1] - pts[i][1]));
  const total = seg.reduce((a, b) => a + b, 0);
  let d = p * total;
  for (let i = 0; i < seg.length; i++) {
    if (d <= seg[i] || i === seg.length - 1) {
      const t = seg[i] ? Math.min(1, d / seg[i]) : 0;
      return [pts[i][0] + (pts[i + 1][0] - pts[i][0]) * t, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * t];
    }
    d -= seg[i];
  }
  return pts[pts.length - 1];
};

/** A line that draws itself between frames a and b. */
export const Wire: React.FC<{ pts: [number, number][]; a: number; b?: number; color?: string; width?: number; dash?: boolean }> = ({ pts, a, b, color = C.line, width = 3, dash }) => {
  const f = useCurrentFrame();
  const p = prog(f, a, b ?? a + 20);
  const len = pts.slice(1).reduce((acc, q, i) => acc + Math.hypot(q[0] - pts[i][0], q[1] - pts[i][1]), 0);
  return (
    <polyline points={pts.map((q) => q.join(",")).join(" ")} fill="none" stroke={color} strokeWidth={width} strokeLinejoin="round" strokeLinecap="round"
      strokeDasharray={dash ? "3 12" : `${len}`} strokeDashoffset={dash ? -f * 1.5 : len * (1 - p)} opacity={dash ? p : 1} />
  );
};

/** Persistent chrome: mark and name top-left, chapter top-right, progress hairline. */
export const Hud: React.FC<{ chapter: string; total: number; start: number }> = ({ chapter, total, start }) => {
  const f = useCurrentFrame();
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <div style={{ position: "absolute", left: 72, top: 44, display: "flex", alignItems: "center", gap: 14, fontFamily: display, fontWeight: 700, fontSize: 24, color: C.text, opacity: 0.92 }}>
        <Toggle size={22} /> flagsmith-promote
      </div>
      <div style={{ position: "absolute", right: 72, top: 48, fontFamily: mono, fontSize: 18, letterSpacing: "0.14em", color: C.muted }}>{chapter}</div>
      <div style={{ position: "absolute", left: 0, bottom: 0, height: 4, width: `${((start + f) / total) * 100}%`, background: C.primary }} />
    </AbsoluteFill>
  );
};

type Line = { text: string; startMs: number; endMs: number };

/** Burned-in subtitles: the narration line being spoken, so the video works with the sound off. */
export const Subtitles: React.FC<{ lines: Line[] }> = ({ lines }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const ms = (f / fps) * 1000;
  const line = lines.find((l) => ms >= l.startMs && ms < l.endMs);
  if (!line) return null;
  return (
    <AbsoluteFill style={{ justifyContent: "flex-end", alignItems: "center", paddingBottom: 34, pointerEvents: "none" }}>
      <div style={{ maxWidth: 1500, padding: "10px 24px", borderRadius: 10, background: "#0b0e13d9", border: `1px solid ${C.border}`,
        fontFamily, fontWeight: 500, fontSize: 36, lineHeight: 1.25, color: C.text, textAlign: "center" }}>{line.text}</div>
    </AbsoluteFill>
  );
};
