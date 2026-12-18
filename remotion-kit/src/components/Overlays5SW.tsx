import React, {useMemo} from 'react';
import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {BRAND_5SW, SAFE_ZONE} from '../brand5sw';

export type TimedWord = {text: string; start: number; end: number; key?: boolean};

export type BannerSpec = {
  kicker: string;
  title: string;
  highlight?: string;
  source?: string;
};

export type CalloutSpec = {
  prefix?: string;
  text: string;
  suffix?: string;
  label: string;
  source?: string;
};

/** Watermark animato permanente in alto + barra di avanzamento gialla anti-scroll */
export const TopBrandBar: React.FC<{speakerTag: string}> = ({speakerTag}) => {
  const frame = useCurrentFrame();
  const {durationInFrames} = useVideoConfig();
  const progress = interpolate(frame, [0, durationInFrames], [0, 100], {extrapolateRight: 'clamp'});

  return (
    <AbsoluteFill style={{pointerEvents: 'none'}}>
      <div style={{position: 'absolute', top: 0, left: 0, right: 0, height: 10, background: 'rgba(255,255,255,0.16)'}}>
        <div style={{width: `${progress}%`, height: '100%', background: BRAND_5SW.yellow}} />
      </div>
      <div
        style={{
          position: 'absolute',
          top: 96,
          left: SAFE_ZONE.side,
          right: SAFE_ZONE.side,
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
        }}
      >
        <div
          style={{
            background: BRAND_5SW.bgDark,
            borderLeft: `8px solid ${BRAND_5SW.yellow}`,
            padding: '10px 20px',
            borderRadius: 8,
            fontFamily: 'Montserrat, sans-serif',
            fontWeight: 900,
            fontSize: 30,
            color: BRAND_5SW.white,
            boxShadow: '0 8px 24px rgba(0,0,0,0.55)',
          }}
        >
          <span style={{color: BRAND_5SW.yellow}}>★</span> 5 STELLE W
        </div>
        <div
          style={{
            background: 'rgba(7,8,12,0.82)',
            padding: '8px 18px',
            borderRadius: 8,
            border: '1px solid rgba(255,214,0,0.45)',
            fontFamily: 'Montserrat, sans-serif',
            fontWeight: 700,
            fontSize: 24,
            color: BRAND_5SW.yellowSoft,
          }}
        >
          {speakerTag}
        </div>
      </div>
    </AbsoluteFill>
  );
};

/** Hook Banner d'assalto nei primi 4.2 secondi */
export const BreakingHookBanner: React.FC<BannerSpec> = ({kicker, title, highlight, source}) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();
  const enter = spring({frame, fps, config: {damping: 14, stiffness: 190}});
  const exit = interpolate(frame, [durationInFrames - 9, durationInFrames], [1, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  const words = title.split(' ');
  return (
    <div
      style={{
        position: 'absolute',
        top: SAFE_ZONE.top + 10,
        left: SAFE_ZONE.side,
        right: SAFE_ZONE.side,
        transform: `translateY(${(1 - enter) * -90}px)`,
        opacity: exit,
      }}
    >
      <div
        style={{
          display: 'inline-block',
          background: BRAND_5SW.crimsonAlert,
          color: BRAND_5SW.white,
          fontFamily: 'Montserrat, sans-serif',
          fontWeight: 900,
          fontSize: 28,
          letterSpacing: 2,
          padding: '7px 18px',
          borderRadius: '8px 8px 0 0',
        }}
      >
        {kicker.toUpperCase()}
      </div>
      <div
        style={{
          background: BRAND_5SW.panelDark,
          border: `3px solid ${BRAND_5SW.yellow}`,
          borderRadius: '0 12px 12px 12px',
          padding: '22px 26px',
          boxShadow: '0 16px 38px rgba(0,0,0,0.68)',
        }}
      >
        <div
          style={{
            fontFamily: 'Montserrat, sans-serif',
            fontWeight: 900,
            fontSize: 52,
            lineHeight: 1.12,
            color: BRAND_5SW.white,
            textTransform: 'uppercase',
          }}
        >
          {words.map((w, idx) => {
            const isHi = highlight && w.toLowerCase().includes(highlight.toLowerCase());
            return (
              <span key={idx} style={{color: isHi ? BRAND_5SW.yellow : BRAND_5SW.white}}>
                {w}{' '}
              </span>
            );
          })}
        </div>
        {source && (
          <div style={{marginTop: 10, fontFamily: 'Montserrat, sans-serif', fontSize: 22, color: BRAND_5SW.grey}}>
            {source}
          </div>
        )}
      </div>
    </div>
  );
};

/** Card numerica animata per rendere il video trasformativo e monetizzabile */
export const FactCardOverlay: React.FC<CalloutSpec> = ({prefix = '', text, suffix = '', label, source}) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();
  const pop = spring({frame, fps, config: {damping: 11, stiffness: 210}});
  const fadeOut = interpolate(frame, [durationInFrames - 8, durationInFrames], [1, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  return (
    <div
      style={{
        position: 'absolute',
        top: 320,
        left: SAFE_ZONE.side,
        right: SAFE_ZONE.side,
        transform: `scale(${pop})`,
        opacity: fadeOut,
        background: BRAND_5SW.panelDark,
        borderLeft: `14px solid ${BRAND_5SW.yellow}`,
        borderRadius: 16,
        padding: '26px 30px',
        boxShadow: '0 20px 50px rgba(0,0,0,0.75)',
      }}
    >
      <div style={{fontFamily: 'Montserrat, sans-serif', fontWeight: 900, fontSize: 92, color: BRAND_5SW.yellow}}>
        {prefix}{text}{suffix}
      </div>
      <div style={{fontFamily: 'Montserrat, sans-serif', fontWeight: 800, fontSize: 36, color: BRAND_5SW.white}}>
        {label}
      </div>
      {source && (
        <div style={{marginTop: 8, fontFamily: 'Montserrat, sans-serif', fontSize: 22, color: BRAND_5SW.grey}}>
          {source}
        </div>
      )}
    </div>
  );
};

/** Sottotitoli Karaoke ad alto impatto (3-4 parole per riga, parola attiva + keyword box giallo) */
export const DynamicCaptions: React.FC<{words: TimedWord[]}> = ({words}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;

  const lines = useMemo(() => {
    const out: TimedWord[][] = [];
    let cur: TimedWord[] = [];
    words.forEach((w, idx) => {
      const prev = words[idx - 1];
      const gap = prev ? w.start - prev.end : 0;
      const chars = cur.reduce((acc, x) => acc + x.text.length + 1, 0) + w.text.length;
      if (cur.length && (cur.length >= 4 || chars > 21 || gap > 0.38)) {
        out.push(cur);
        cur = [];
      }
      cur.push(w);
    });
    if (cur.length) out.push(cur);
    return out;
  }, [words]);

  const activeLine = lines.find((l, idx) => {
    const next = lines[idx + 1];
    return t >= l[0].start && (next ? t < next[0].start : t <= l[l.length - 1].end + 0.5);
  });

  if (!activeLine) return null;

  return (
    <div
      style={{
        position: 'absolute',
        bottom: SAFE_ZONE.bottom,
        left: SAFE_ZONE.side,
        right: SAFE_ZONE.side,
        textAlign: 'center',
      }}
    >
      <div
        style={{
          display: 'inline-flex',
          flexWrap: 'wrap',
          justifyContent: 'center',
          gap: '10px 14px',
          background: 'rgba(7, 8, 12, 0.72)',
          padding: '16px 26px',
          borderRadius: 16,
        }}
      >
        {activeLine.map((w, i) => {
          const isSpoken = t >= w.start && t <= w.end + 0.08;
          const isKey = w.key;
          return (
            <span
              key={i}
              style={{
                fontFamily: 'Montserrat, sans-serif',
                fontWeight: 900,
                fontSize: 58,
                textTransform: 'uppercase',
                padding: isKey ? '2px 12px' : '2px 4px',
                borderRadius: 8,
                background: isKey ? BRAND_5SW.yellow : 'transparent',
                color: isKey ? BRAND_5SW.black : isSpoken ? BRAND_5SW.yellow : BRAND_5SW.white,
                textShadow: isKey ? 'none' : '0 4px 14px rgba(0,0,0,0.95)',
                transform: isSpoken ? 'scale(1.07)' : 'scale(1)',
              }}
            >
              {w.text}
            </span>
          );
        })}
      </div>
    </div>
  );
};
