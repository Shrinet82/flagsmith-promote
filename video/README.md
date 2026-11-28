# Demo video

Watch it: https://youtu.be/kt6Zpe8SZl0

A 2:58 video (1920×1080, 30 fps) built in [Remotion](https://www.remotion.dev) and rendered on Remotion Lambda. Nothing in the terminal scenes was typed by hand: they replay recorded agent sessions.

| Scene | What it shows | Source |
|---|---|---|
| The problem | a release half-promoted: checkout-v2 on, beta-testers override missing | the benchmark's no-skill release trials |
| Flagsmith #542 | Flagsmith's own issue, open since 2021, asking for this job | github.com/Flagsmith/flagsmith/issues/542 and #7072 |
| Why it's hard | override priority, null values, Cloud's cached environment document | found on self-hosted and Cloud Flagsmith |
| Plan, rehearse, approve and apply | a real Claude Code session (Sonnet 5.5) on **Flagsmith Cloud**, releasing by tag | `public/capture/tag-cloud.json` |
| In the dashboard | real Flagsmith Cloud dashboard screenshots of Production-demo before and after one apply, and checkout-v2's overrides in their new order. The promotion was rolled back afterwards | `public/dash/*.jpg`, captured in the browser while signed in to app.flagsmith.com |
| Drift guard | a second Cloud session: a hotfix lands between the plan and the approval, and `apply` refuses | `public/capture/drift-cloud.json` |
| Architecture | agent, SKILL.md, `promote.py`, the CLI commands it uses, the three environments | the skill's code |
| Benchmark | 36 trials, six scenarios, with and without the skill | `src/bench.json`, made from `bench/results` |

## How it is made

1. **Record the sessions.** `capture/capture_agent.py` uses the benchmark's setup: a fresh seed, the same prompt, the same tools and the skill installed. It also asks Claude Code for `stream-json`, so every tool call and its output is saved with a timestamp.
   ```bash
   python3 video/capture/capture_agent.py tag cloud --project "My first project" --pair Staging-demo,Production-demo
   python3 video/capture/capture_agent.py drift cloud --project "My first project" --pair Staging-demo,Production-demo
   python3 video/capture/bench_summary.py
   ```
   Earlier self-hosted recordings (v1.1) are kept in `capture/archive/` and `capture/release-concurrent-eof.json`.
2. **Narration** is Amazon Polly (generative voice "Matthew") reading `vo.json`, normalised to -15 LUFS with ffmpeg. "GitHub" is written "Git Hub" there: read as one word, the voice said "Gite-hub".
3. **Captions** are burned in, so the video works with the sound off. AWS Transcribe times every spoken word, and the script's own words are aligned to those times letter by letter, so the captions show exactly what was written ("GitHub", "2021", "#542") rather than Transcribe's spelling: `python3 video/capture/make_captions.py <Transcribe JSON folder>` writes `public/captions.json`.
4. **Preview** with `npx remotion studio`.
5. **Render** on Remotion Lambda (function `remotion-render-4-0-535-mem3008mb-disk2048mb-900sec`):
   ```bash
   npx remotion lambda sites create src/index.ts --site-name=flagsmith-promote --region=us-east-1
   npx remotion lambda render flagsmith-promote Main out/flagsmith-promote.mp4 --region=us-east-1
   ```
   The render used 99 Lambdas, took 30 s and cost about $0.07.

## Credits

Only the music licence requires attribution. The video doesn't show credits on screen, so put the music line in the video's description wherever it is posted.

- Music: "Happy Beats / Business Moves Vol. 1" by Sascha Ende, [ende.app](https://ende.app/en), licensed under CC BY 4.0.
- Sound effects: [Kenney](https://kenney.nl), CC0.
- Fonts: Space Grotesk, Inter and JetBrains Mono, from Google Fonts.
