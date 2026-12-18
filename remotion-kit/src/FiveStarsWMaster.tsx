import React from 'react';
import {AbsoluteFill, interpolate, OffthreadVideo, Sequence, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {BRAND_5SW, secToFrames} from './brand5sw';
import {FiveStarsStinger, STINGER_FRAMES} from './components/FiveStarsStinger';
import {
  BannerSpec,
  BreakingHookBanner,
  CalloutSpec,
  DynamicCaptions,
  FactCardOverlay,
  TimedWord,
  TopBrandBar,
} from './components/Overlays5SW';

export type SingleProps = {
  primaryVideo: string;
  primaryDuration: number;
  speakerTag: string;
  banner?: BannerSpec | null;
  words: TimedWord[];
  callouts: {at: number; dur?: number; props: CalloutSpec}[];
};

export type ComboProps = SingleProps & {
  curroVideo: string;
  curroDuration: number;
  curroWords: TimedWord[];
  curroRoleTag: string;
};

/** Regia virtuale anti-noia: alterna piano normale (100%) e punch-in (110%) ogni ~5.5 secondi */
const AutoPunchCamera: React.FC<{children: React.ReactNode}> = ({children}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const cycle = Math.floor(frame / (fps * 5.5)) % 2;
  const scale = cycle === 1 ? 1.1 : 1.0 + interpolate(frame % (fps * 5.5), [0, fps * 5.5], [0, 0.035]);
  return <AbsoluteFill style={{transform: `scale(${scale})`, transformOrigin: '50% 36%'}}>{children}</AbsoluteFill>;
};

export const FiveStarsWSingle: React.FC<SingleProps> = ({
  primaryVideo,
  speakerTag,
  banner,
  words,
  callouts,
}) => {
  const {fps} = useVideoConfig();
  return (
    <AbsoluteFill style={{backgroundColor: BRAND_5SW.bgDark}}>
      <AutoPunchCamera>
        {primaryVideo && <OffthreadVideo src={staticFile(primaryVideo)} />}
      </AutoPunchCamera>

      <TopBrandBar speakerTag={speakerTag} />

      {banner && (
        <Sequence from={0} durationInFrames={secToFrames(4.2, fps)}>
          <BreakingHookBanner {...banner} />
        </Sequence>
      )}

      {callouts.map((c, idx) => (
        <Sequence key={idx} from={secToFrames(c.at, fps)} durationInFrames={secToFrames(c.dur ?? 3.2, fps)}>
          <FactCardOverlay {...c.props} />
        </Sequence>
      ))}

      <DynamicCaptions words={words} />
    </AbsoluteFill>
  );
};

export const FiveStarsWCombo: React.FC<ComboProps> = ({
  primaryVideo,
  primaryDuration,
  speakerTag,
  banner,
  words,
  callouts,
  curroVideo,
  curroDuration,
  curroWords,
  curroRoleTag,
}) => {
  const {fps} = useVideoConfig();
  const cutFrame = secToFrames(primaryDuration, fps);
  const curroFrames = secToFrames(curroDuration, fps);

  return (
    <AbsoluteFill style={{backgroundColor: BRAND_5SW.bgDark}}>
      {/* Parte 1: Clip Conte / M5S */}
      <Sequence from={0} durationInFrames={cutFrame}>
        <FiveStarsWSingle
          primaryVideo={primaryVideo}
          primaryDuration={primaryDuration}
          speakerTag={speakerTag}
          banner={banner}
          words={words}
          callouts={callouts}
        />
      </Sequence>

      {/* Parte 2: Controcampo ed Analisi Economica di Giovanni Curro */}
      <Sequence from={cutFrame} durationInFrames={curroFrames}>
        <AbsoluteFill>
          <AutoPunchCamera>
            {curroVideo && <OffthreadVideo src={staticFile(curroVideo)} />}
          </AutoPunchCamera>
          <TopBrandBar speakerTag={curroRoleTag} />
          <DynamicCaptions words={curroWords} />
        </AbsoluteFill>
      </Sequence>

      {/* Stinger animato 5 Stelle W a cavallo dello stacco */}
      <Sequence from={Math.max(0, cutFrame - Math.floor(STINGER_FRAMES / 2))} durationInFrames={STINGER_FRAMES}>
        <FiveStarsStinger />
      </Sequence>
    </AbsoluteFill>
  );
};
