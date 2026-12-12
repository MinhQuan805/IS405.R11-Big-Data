import React from "react";
import { Composition } from "remotion";
import { StudyVideo1212, TOTAL_FRAMES_1212 } from "./video";

export const RemotionRoot: React.FC = () => (
  <Composition
    id="big-data"
    component={StudyVideo1212}
    durationInFrames={TOTAL_FRAMES_1212}
    fps={30}
    width={1920}
    height={1080}
  />
);
