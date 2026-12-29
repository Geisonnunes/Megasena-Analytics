/**
 * Escala divergente do volante: azul (abaixo do esperado) ↔ cinza neutro ↔ ouro (acima).
 * É só apresentação: o desvio (z) vem pronto do backend.
 *
 * A escala é discreta (7 faixas) e cada cor é ajustada até o texto sobre ela ter contraste >= 4,5:1.
 */
type RGB = [number, number, number];
const NEUTRAL: RGB = [0x3a, 0x3d, 0x44];
const BELOW: RGB = [0x4f, 0x8f, 0xe0];
const ABOVE: RGB = [0xd8, 0xb0, 0x4a];
const LIGHT: RGB = [0xe9, 0xe6, 0xdf];
const DARK: RGB = [0x14, 0x16, 0x1a];
export const Z_CLIP = 3;
export const MIN_CONTRAST = 4.5;

function luminance([r, g, b]: RGB): number {
  const f = (v: number) => {
    const s = v / 255;
    return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
}

export function contrast(a: RGB, b: RGB): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

const best = (bg: RGB) => Math.max(contrast(bg, LIGHT), contrast(bg, DARK));

function mix(t: number, end: RGB): RGB {
  return NEUTRAL.map((n, i) => Math.round(n + (end[i] - n) * t)) as RGB;
}

/** Empurra a cor para mais escura/clara até o melhor texto atingir o contraste mínimo. */
function adjust(c: RGB): RGB {
  let cur = c;
  for (let i = 0; i < 40 && best(cur) < MIN_CONTRAST; i++) {
    const darker = luminance(cur) < 0.2;
    cur = cur.map((v) => Math.round(darker ? v * 0.95 : v + (255 - v) * 0.06)) as RGB;
  }
  return cur;
}

/** Faixa do desvio: 0 = neutro; ±1, ±2, ±3 = |z| em [0,5;1,5), [1,5;2,5), >= 2,5. */
export function bucket(z: number): number {
  const m = Math.min(3, Math.floor(Math.abs(z) + 0.5));
  return z < 0 && m > 0 ? -m : m;
}

const CACHE = new Map<number, { bg: RGB; fg: RGB }>();
function entry(b: number) {
  let e = CACHE.get(b);
  if (!e) {
    const bg = b === 0 ? NEUTRAL : adjust(mix(Math.abs(b) / Z_CLIP, b < 0 ? BELOW : ABOVE));
    e = { bg, fg: contrast(bg, LIGHT) >= contrast(bg, DARK) ? LIGHT : DARK };
    CACHE.set(b, e);
  }
  return e;
}

const css = (c: RGB) => `rgb(${c[0]} ${c[1]} ${c[2]})`;
export const divergingColor = (z: number) => css(entry(bucket(z)).bg);
export const textOn = (z: number) => css(entry(bucket(z)).fg);

/** Pontos da legenda: um por faixa. */
export const LEGEND_STOPS = [-3, -2, -1, 0, 1, 2, 3];
