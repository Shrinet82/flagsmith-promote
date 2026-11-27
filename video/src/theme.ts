import { loadFont as loadDisplay } from "@remotion/google-fonts/SpaceGrotesk";
import { loadFont as loadBody } from "@remotion/google-fonts/Inter";
import { loadFont as loadMono } from "@remotion/google-fonts/JetBrainsMono";

export const { fontFamily: display } = loadDisplay("normal", { weights: ["500", "700"], subsets: ["latin"] });
export const { fontFamily } = loadBody("normal", { weights: ["400", "500", "600"], subsets: ["latin"] });
export const { fontFamily: mono } = loadMono("normal", { weights: ["400", "500", "700"], subsets: ["latin"] });

// Ink ground, one violet accent, and the three states a flag change can end in.
export const C = {
  bg: "#0b0e13",
  surface: "#12161d",
  surface2: "#181d25",
  border: "#272e39",
  text: "#edf1f7",
  muted: "#8d97a7",
  dim: "#5b6576",
  primary: "#7c6cf2",
  line: "#a69cff",
  green: "#3dd68c",
  amber: "#f2b33d",
  red: "#f06a6a",
};

export const FPS = 30;
