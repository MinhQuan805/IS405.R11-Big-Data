import { loadFont as loadFraunces } from '@remotion/google-fonts/Fraunces';
import { loadFont as loadInter } from '@remotion/google-fonts/Inter';
import { loadFont as loadMono } from '@remotion/google-fonts/JetBrainsMono';
import { Easing } from 'remotion';

const opts = { subsets: ['vietnamese', 'latin'] as ('vietnamese' | 'latin')[], ignoreTooManyRequestsWarning: true };

export const F = {
  serif: loadFraunces('normal', { weights: ['500', '600', '700'], ...opts }).fontFamily,
  serifItalic: loadFraunces('italic', { weights: ['500', '600'], ...opts }).fontFamily,
  sans: loadInter('normal', { weights: ['400', '500', '600', '700'], ...opts }).fontFamily,
  mono: loadMono('normal', { weights: ['400', '500', '700'], ...opts }).fontFamily,
};

export const C = {
  paper: '#FAF8F5',
  card: '#FFFFFF',
  parchment: '#F3EEE4',
  ink: '#1A1816',
  ink2: 'rgba(26,24,22,0.62)',
  ink3: 'rgba(26,24,22,0.38)',
  line: 'rgba(26,24,22,0.12)',
  hair: 'rgba(26,24,22,0.22)',
  accent: '#C6532A', // đất nung: một thứ duy nhất cần nhìn
  accentSoft: 'rgba(198,83,42,0.12)',
  blue: '#2F5D7C', // xanh mực: dữ liệu thứ hai khi so sánh
  blueSoft: 'rgba(47,93,124,0.12)',
  good: '#4F7A4A',
  goodSoft: 'rgba(79,122,74,0.13)',
  bad: '#A23B2A',
  badSoft: 'rgba(162,59,42,0.12)',
  grey: '#B9B2A6',
};

export const FPS = 30;
export const W = 1920;
export const H = 1080;

export const EASE_OUT = Easing.bezier(0.215, 0.61, 0.355, 1); // power3.out
export const EASE_IO = Easing.bezier(0.645, 0.045, 0.355, 1);

export const shadow = '0 18px 40px rgba(26,24,22,0.08), 0 3px 10px rgba(26,24,22,0.05)';

/** Định dạng số kiểu Việt: 0,878 ; 9.640.366 */
export const vn = (x: number, digits = 0) =>
  x.toLocaleString('de-DE', { minimumFractionDigits: digits, maximumFractionDigits: digits });
