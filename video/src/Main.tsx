import React from "react";
import { AbsoluteFill, Sequence, interpolate, staticFile } from "remotion";
import { Audio } from "@remotion/media";
import { TransitionSeries, linearTiming } from "@remotion/transitions";
import { fade } from "@remotion/transitions/fade";
import { C } from "./theme";
import { Hud, SegProps, Subtitles, VO_START } from "./ui";
import { Apply, Arch, Bench, Dash, Drift, Guard, Hard, Hook, Impact, Meet, Outro, Plan } from "./Scenes";
import VO from "../vo.json";
import CAPTIONS from "../public/captions.json";

const T = 12;
// Narration length in seconds per segment (ffprobe of public/vo/*.mp3, made by Amazon Polly).
const LEN: Record<string, number> = {
  "01-hook": 9.744, "02-impact": 12.288, "03-hard": 14.016, "04-meet": 11.928, "05-plan": 16.848,
  "06-apply": 13.152, "06b-dash": 11.496, "07-drift": 8.376, "07b-guard": 12.048, "08-arch": 24, "09-bench": 17.736, "10-outro": 8.088,
};
const SEGS: { key: string; C: React.FC<SegProps>; chapter: string; extra?: number }[] = [
  { key: "01-hook", C: Hook, chapter: "THE PROBLEM", extra: 10 },
  { key: "02-impact", C: Impact, chapter: "FLAGSMITH #542", extra: 10 },
  { key: "03-hard", C: Hard, chapter: "WHY IT'S HARD", extra: 12 },
  { key: "04-meet", C: Meet, chapter: "", extra: 10 },
  { key: "05-plan", C: Plan, chapter: "01 · PLAN + REHEARSE", extra: 12 },
  { key: "06-apply", C: Apply, chapter: "02 · APPROVE + APPLY", extra: 12 },
  { key: "06b-dash", C: Dash, chapter: "02 · IN THE DASHBOARD", extra: 12 },
  { key: "07-drift", C: Drift, chapter: "03 · DRIFT GUARD", extra: 15 },
  { key: "07b-guard", C: Guard, chapter: "04 · EXPERIMENT GUARD", extra: 14 },
  { key: "08-arch", C: Arch, chapter: "ARCHITECTURE", extra: 14 },
  { key: "09-bench", C: Bench, chapter: "BENCHMARK", extra: 14 },
  { key: "10-outro", C: Outro, chapter: "", extra: 30 },
];
const PLAN = SEGS.map((s) => ({ ...s, vo: LEN[s.key], d: Math.ceil((LEN[s.key] + 1.1) * 30) + VO_START + (s.extra ?? 0) }));
const STARTS = PLAN.map((_, i) => PLAN.slice(0, i).reduce((a, s) => a + s.d - T, 0));
export const TOTAL = PLAN.reduce((a, s) => a + s.d, 0) - T * (PLAN.length - 1);
/** Scene id -> its own duration, for the standalone scene compositions. */
export const SCENES = PLAN.map((s) => ({ id: s.key.replace(/^\d+[a-z]?-/, ""), C: s.C, d: s.d, vo: s.vo, text: (VO as Record<string, string>)[s.key] }));

export const Main: React.FC = () => (
  <AbsoluteFill style={{ background: C.bg }}>
    <TransitionSeries>
      {PLAN.flatMap((s, i) => [
        ...(i ? [<TransitionSeries.Transition key={`t${i}`} presentation={fade()} timing={linearTiming({ durationInFrames: T })} />] : []),
        <TransitionSeries.Sequence key={s.key} durationInFrames={s.d}>
          <s.C d={s.d} vo={s.vo} text={(VO as Record<string, string>)[s.key]} />
          {s.chapter ? <Hud chapter={s.chapter} total={TOTAL} start={STARTS[i]} /> : null}
        </TransitionSeries.Sequence>,
      ])}
    </TransitionSeries>
    {PLAN.map((s, i) => (
      <Sequence key={s.key} from={STARTS[i] + VO_START} durationInFrames={Math.ceil(s.vo * 30) + 6}>
        <Audio src={staticFile(`vo/${s.key}.mp3`)} />
        <Subtitles lines={(CAPTIONS as Record<string, { text: string; startMs: number; endMs: number }[]>)[s.key]} />
      </Sequence>
    ))}
    <Audio src={staticFile("music.mp3")} volume={(f) => interpolate(f, [0, 30, TOTAL - 120, TOTAL - 70, TOTAL], [0, 0.07, 0.07, 0.22, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })} />
  </AbsoluteFill>
);
