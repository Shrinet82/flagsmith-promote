import React from "react";
import { AbsoluteFill, Sequence, interpolate, staticFile } from "remotion";
import { Audio } from "@remotion/media";
import { TransitionSeries, linearTiming } from "@remotion/transitions";
import { fade } from "@remotion/transitions/fade";
import { C } from "./theme";
import { Hud, SegProps, VO_START } from "./ui";
import { Apply, Arch, Bench, Dash, Drift, Hard, Hook, Impact, Meet, Outro, Plan } from "./Scenes";
import VO from "../vo.json";

const T = 12;
// Narration length in seconds per segment (ffprobe of public/vo/*.mp3, made by Amazon Polly).
const LEN: Record<string, number> = {
  "01-hook": 11.592, "02-impact": 12.288, "03-hard": 14.016, "04-meet": 11.928, "05-plan": 16.272,
  "06-apply": 11.88, "06b-dash": 12.696, "07-drift": 8.376, "08-arch": 29.208, "09-bench": 19.92, "10-outro": 8.112,
};
const SEGS: { key: string; C: React.FC<SegProps>; chapter: string; extra?: number }[] = [
  { key: "01-hook", C: Hook, chapter: "THE PROBLEM", extra: 10 },
  { key: "02-impact", C: Impact, chapter: "FLAGSMITH #542", extra: 15 },
  { key: "03-hard", C: Hard, chapter: "WHY IT'S HARD", extra: 20 },
  { key: "04-meet", C: Meet, chapter: "", extra: 10 },
  { key: "05-plan", C: Plan, chapter: "01 · PLAN + REHEARSE", extra: 25 },
  { key: "06-apply", C: Apply, chapter: "02 · APPROVE + APPLY", extra: 25 },
  { key: "06b-dash", C: Dash, chapter: "02 · IN THE DASHBOARD", extra: 25 },
  { key: "07-drift", C: Drift, chapter: "03 · DRIFT GUARD", extra: 40 },
  { key: "08-arch", C: Arch, chapter: "ARCHITECTURE", extra: 30 },
  { key: "09-bench", C: Bench, chapter: "BENCHMARK", extra: 30 },
  { key: "10-outro", C: Outro, chapter: "", extra: 60 },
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
      </Sequence>
    ))}
    <Audio src={staticFile("music.mp3")} volume={(f) => interpolate(f, [0, 30, TOTAL - 120, TOTAL - 70, TOTAL], [0, 0.07, 0.07, 0.22, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })} />
  </AbsoluteFill>
);
