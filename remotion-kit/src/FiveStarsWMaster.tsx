import React from 'react';
import {
  AbsoluteFill,
  interpolate,
  OffthreadVideo,
  Sequence,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import {BRAND_5SW, secToFrames} from './brand5sw';
import {FiveStarsStinger, STINGER_FRAMES} from './components/FiveStarsStinger';
import {
  BannerSpec,
  BreakingHookBanner,
  CalloutSpec,
  DynamicCaptions,
  FactCardOverlay,
  TimedWord,
} from './components/Overlays5SW';

export type SingleProps = {
  primaryVideo: string;
  primaryDuration: number;
  speakerTag: string;
  brandHeader?: string;
  outroCta?: string;
  outroHandle?: string;
  banner?: BannerSpec | null;
  words: TimedWord[];
  callouts: {at: number; dur?: number; props: CalloutSpec}[];
  showOutro?: boolean;
};

export type ComboProps = SingleProps & {
  curroVideo: string;
  curroDuration: number;
  curroWords: TimedWord[];
  curroRoleTag: string;
};

const M5S_YELLOW = '#F5C518';
const M5S_DARK = '#111827';

/** Header minimal pulito in stile MoVimento 5 Stelle (senza dicitura Agente Autonomo) */
const MinimalHeader5SW: React.FC<{brandHeader: string; speakerTag: string}> = ({
  brandHeader,
  speakerTag,
}) => {
  return (
    <div
      style={{
        position: 'absolute',
        top: 0,
        left: 0,
        right: 0,
        backgroundColor: 'rgba(255, 255, 255, 0.96)',
        borderBottom: `6px solid ${M5S_YELLOW}`,
        padding: '28px 36px 22px 36px',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        boxShadow: '0 8px 24px rgba(0, 0, 0, 0.14)',
        zIndex: 20,
      }}
    >
      <div
        style={{
          color: M5S_YELLOW,
          fontSize: 28,
          letterSpacing: 8,
          lineHeight: 1,
          marginBottom: 8,
        }}
      >
        ★★★★★
      </div>
      <div
        style={{
          color: M5S_DARK,
          fontSize: 40,
          fontWeight: 900,
          letterSpacing: 2,
          fontFamily: 'system-ui, -apple-system, sans-serif',
          lineHeight: 1.05,
        }}
      >
        {brandHeader}
      </div>
      <div
        style={{
          marginTop: 8,
          padding: '6px 20px',
          borderRadius: 999,
          backgroundColor: M5S_DARK,
          color: '#FFFFFF',
          fontSize: 24,
          fontWeight: 700,
          letterSpacing: 1,
          textTransform: 'uppercase',
          fontFamily: 'system-ui, -apple-system, sans-serif',
        }}
      >
        {speakerTag}
      </div>
    </div>
  );
};

/** Animazione di chiusura (Outro) che invita a seguire la pagina */
const FollowPageOutro: React.FC<{
  brandHeader: string;
  outroCta: string;
  outroHandle: string;
}> = ({brandHeader, outroCta, outroHandle}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();

  const fadeIn = interpolate(frame, [0, 12], [0, 1], {extrapolateRight: 'clamp'});
  const pop = spring({frame, fps, config: {damping: 12, stiffness: 140}});
  const ctaSlide = interpolate(frame, [10, 26], [36, 0], {extrapolateRight: 'clamp'});
  const ctaOpacity = interpolate(frame, [10, 24], [0, 1], {extrapolateRight: 'clamp'});
  const pulse = 1 + 0.04 * Math.sin(frame / 4);

  return (
    <AbsoluteFill
      style={{
        backgroundColor: '#FFFFFF',
        opacity: fadeIn,
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        padding: 60,
        zIndex: 50,
        fontFamily: 'system-ui, -apple-system, sans-serif',
      }}
    >
      <div
        style={{
          transform: `scale(${pop})`,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
        }}
      >
        <div
          style={{
            color: M5S_YELLOW,
            fontSize: 64,
            letterSpacing: 14,
            marginBottom: 16,
          }}
        >
          ★★★★★
        </div>
        <div
          style={{
            color: M5S_DARK,
            fontSize: 78,
            fontWeight: 900,
            letterSpacing: 3,
            textAlign: 'center',
          }}
        >
          {brandHeader}
        </div>
        <div
          style={{
            width: 140,
            height: 8,
            backgroundColor: M5S_YELLOW,
            borderRadius: 4,
            marginTop: 24,
            marginBottom: 42,
          }}
        />
      </div>

      <div
        style={{
          opacity: ctaOpacity,
          transform: `translateY(${ctaSlide}px) scale(${pulse})`,
          backgroundColor: M5S_DARK,
          color: '#FFFFFF',
          border: `5px solid ${M5S_YELLOW}`,
          borderRadius: 999,
          padding: '24px 56px',
          fontSize: 42,
          fontWeight: 900,
          letterSpacing: 2,
          textTransform: 'uppercase',
          boxShadow: '0 14px 32px rgba(0, 0, 0, 0.18)',
        }}
      >
        {outroCta}
      </div>

      <div
        style={{
          opacity: ctaOpacity,
          marginTop: 28,
          color: '#4B5563',
          fontSize: 32,
          fontWeight: 700,
          letterSpacing: 1,
        }}
      >
        Facebook • {outroHandle}
      </div>
    </AbsoluteFill>
  );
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
  brandHeader = '5 STELLE W',
  outroCta = 'SEGUI LA PAGINA',
  outroHandle = '@5stellew',
  banner,
  words,
  callouts,
  showOutro = true,
}) => {
  const {fps, durationInFrames} = useVideoConfig();
  const outroFrames = secToFrames(2.8, fps);
  const outroStart = Math.max(0, durationInFrames - outroFrames);

  return (
    <AbsoluteFill style={{backgroundColor: BRAND_5SW.bgDark}}>
      <AutoPunchCamera>
        {primaryVideo && <OffthreadVideo src={staticFile(primaryVideo)} />}
      </AutoPunchCamera>

      <MinimalHeader5SW brandHeader={brandHeader} speakerTag={speakerTag} />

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

      {showOutro && (
        <Sequence from={outroStart} durationInFrames={outroFrames}>
          <FollowPageOutro
            brandHeader={brandHeader}
            outroCta={outroCta}
            outroHandle={outroHandle}
          />
        </Sequence>
      )}
    </AbsoluteFill>
  );
};

export const FiveStarsWCombo: React.FC<ComboProps> = ({
  primaryVideo,
  primaryDuration,
  speakerTag,
  brandHeader = '5 STELLE W',
  outroCta = 'SEGUI LA PAGINA',
  outroHandle = '@5stellew',
  banner,
  words,
  callouts,
  curroVideo,
  curroDuration,
  curroWords,
  curroRoleTag,
}) => {
  const {fps, durationInFrames} = useVideoConfig();
  const cutFrame = secToFrames(primaryDuration, fps);
  const curroFrames = secToFrames(curroDuration, fps);
  const outroFrames = secToFrames(2.8, fps);
  const outroStart = Math.max(0, durationInFrames - outroFrames);

  return (
    <AbsoluteFill style={{backgroundColor: BRAND_5SW.bgDark}}>
      {/* Parte 1: Clip Conte / M5S */}
      <Sequence from={0} durationInFrames={cutFrame}>
        <FiveStarsWSingle
          primaryVideo={primaryVideo}
          primaryDuration={primaryDuration}
          speakerTag={speakerTag}
          brandHeader={brandHeader}
          banner={banner}
          words={words}
          callouts={callouts}
          showOutro={false}
        />
      </Sequence>

      {/* Parte 2: Controcampo ed Analisi Economica di Giovanni Curro */}
      <Sequence from={cutFrame} durationInFrames={curroFrames}>
        <AbsoluteFill>
          <AutoPunchCamera>
            {curroVideo && <OffthreadVideo src={staticFile(curroVideo)} />}
          </AutoPunchCamera>
          <MinimalHeader5SW brandHeader={brandHeader} speakerTag={curroRoleTag} />
          <DynamicCaptions words={curroWords} />
        </AbsoluteFill>
      </Sequence>

      {/* Stinger animato 5 Stelle W a cavallo dello stacco */}
      <Sequence from={Math.max(0, cutFrame - Math.floor(STINGER_FRAMES / 2))} durationInFrames={STINGER_FRAMES}>
        <FiveStarsStinger />
      </Sequence>

      {/* Animazione di chiusura unica alla fine del video */}
      <Sequence from={outroStart} durationInFrames={outroFrames}>
        <FollowPageOutro
          brandHeader={brandHeader}
          outroCta={outroCta}
          outroHandle={outroHandle}
        />
      </Sequence>
    </AbsoluteFill>
  );
};
