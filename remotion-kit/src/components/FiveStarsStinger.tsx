import React from 'react';
import {AbsoluteFill, Easing, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {BRAND_5SW} from '../brand5sw';

export const STINGER_FRAMES = 16;

/** Transizione animata '5 STELLE W' con 5 stelle dinamiche e taglio diagonale giallo/nero. */
export const FiveStarsStinger: React.FC = () => {
  const frame = useCurrentFrame();
  const {durationInFrames, fps, width, height} = useVideoConfig();
  const mid = durationInFrames / 2;

  const sweepYellow = interpolate(frame, [0, mid - 1, durationInFrames], [-130, 0, 135], {
    easing: Easing.inOut(Easing.cubic),
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  const sweepDark = interpolate(frame, [1, mid, durationInFrames], [-135, 0, 130], {
    easing: Easing.inOut(Easing.cubic),
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  const badgePop = spring({frame: frame - 2, fps, config: {damping: 12, stiffness: 220}});
  const badgeOpacity = interpolate(frame, [mid - 5, mid, mid + 5], [0, 1, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  return (
    <AbsoluteFill style={{overflow: 'hidden', pointerEvents: 'none'}}>
      <div
        style={{
          position: 'absolute',
          top: -200,
          left: -width * 0.25,
          width: width * 1.5,
          height: height + 400,
          background: BRAND_5SW.yellow,
          transform: `translateX(${sweepYellow}%) skewX(-12deg)`,
        }}
      />
      <div
        style={{
          position: 'absolute',
          top: -200,
          left: -width * 0.25,
          width: width * 1.5,
          height: height + 400,
          background: BRAND_5SW.bgDark,
          transform: `translateX(${sweepDark}%) skewX(-12deg)`,
        }}
      />
      <AbsoluteFill style={{justifyContent: 'center', alignItems: 'center', opacity: badgeOpacity}}>
        <div style={{transform: `scale(${badgePop})`, textAlign: 'center'}}>
          <div style={{fontSize: 64, color: BRAND_5SW.yellow, letterSpacing: 12}}>★★★★★</div>
          <div
            style={{
              fontFamily: 'Montserrat, sans-serif',
              fontWeight: 900,
              fontSize: 74,
              color: BRAND_5SW.white,
              letterSpacing: 4,
            }}
          >
            5 STELLE <span style={{color: BRAND_5SW.yellow}}>W</span>
          </div>
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
