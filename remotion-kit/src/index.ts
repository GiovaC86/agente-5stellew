import React from 'react';
import {Composition, registerRoot} from 'remotion';
import {secToFrames, VIDEO_SPEC} from './brand5sw';
import {ComboProps, FiveStarsWCombo, FiveStarsWSingle, SingleProps} from './FiveStarsWMaster';

const defaultSingle: SingleProps = {
  primaryVideo: '',
  primaryDuration: 45,
  speakerTag: 'Giuseppe Conte',
  banner: {
    kicker: 'SCONTRO IN AULA',
    title: 'Manovra: ecco chi paga davvero il conto',
    highlight: 'paga',
    source: 'Fonte: Camera dei Deputati',
  },
  words: [],
  callouts: [],
};

const defaultCombo: ComboProps = {
  ...defaultSingle,
  primaryDuration: 18,
  curroVideo: '',
  curroDuration: 46,
  curroWords: [],
  curroRoleTag: "L'analisi dei conti — Giovanni Currò",
};

export const RemotionRoot: React.FC = () => (
  <>
    <Composition
      id="FiveStarsWSingle"
      component={FiveStarsWSingle}
      width={VIDEO_SPEC.width}
      height={VIDEO_SPEC.height}
      fps={VIDEO_SPEC.fps}
      durationInFrames={secToFrames(45)}
      defaultProps={defaultSingle}
      calculateMetadata={({props}) => ({
        durationInFrames: secToFrames(props.primaryDuration || 45),
      })}
    />
    <Composition
      id="FiveStarsWCombo"
      component={FiveStarsWCombo}
      width={VIDEO_SPEC.width}
      height={VIDEO_SPEC.height}
      fps={VIDEO_SPEC.fps}
      durationInFrames={secToFrames(64)}
      defaultProps={defaultCombo}
      calculateMetadata={({props}) => ({
        durationInFrames: secToFrames((props.primaryDuration || 18) + (props.curroDuration || 46)),
      })}
    />
  </>
);

registerRoot(RemotionRoot);
