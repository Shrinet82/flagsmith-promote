import { Composition, Folder } from "remotion";
import { Main, SCENES, TOTAL } from "./Main";
import { FPS } from "./theme";

export const RemotionRoot: React.FC = () => (
  <>
    <Folder name="Scenes">
      {SCENES.map((s) => (
        <Composition key={s.id} id={s.id} component={s.C} durationInFrames={s.d} fps={FPS} width={1920} height={1080} defaultProps={{ d: s.d, vo: s.vo, text: s.text }} />
      ))}
    </Folder>
    <Composition id="Main" component={Main} durationInFrames={TOTAL} fps={FPS} width={1920} height={1080} />
  </>
);
