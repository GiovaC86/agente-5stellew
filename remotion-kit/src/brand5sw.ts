// Brand Tokens — Pagina "5 Stelle W" (https://www.facebook.com/5stellew)
// Separato dal brand istituzionale Studio Currò per mantenere la regola di comunicazione indiretta.
import '@fontsource/montserrat/700.css';
import '@fontsource/montserrat/800.css';
import '@fontsource/montserrat/900.css';

export const BRAND_5SW = {
  bgDark: '#07080C',
  panelDark: 'rgba(10, 12, 18, 0.92)',
  yellow: '#FFD600',       // Giallo 5 Stelle ad alta visibilita mobile
  yellowSoft: '#FFE761',
  crimsonAlert: '#E51937', // Accento breaking/dato critico
  white: '#FFFFFF',
  grey: '#C9CDD6',
  black: '#000000',
} as const;

export const VIDEO_SPEC = {
  width: 1080,
  height: 1920,
  fps: 30,
} as const;

export const SAFE_ZONE = {
  top: 190,
  bottom: 450,
  side: 64,
} as const;

export const secToFrames = (s: number, fps = 30) => Math.max(1, Math.round(s * fps));
