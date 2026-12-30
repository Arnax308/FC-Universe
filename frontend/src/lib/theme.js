// Club colours -> CSS variables, kept readable on the dark night background.
import { kitBackground, kitOf } from './kits'

const hexToRgb = (hex) => {
  const m = /^#?([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(hex || '')
  return m ? m.slice(1).map((x) => parseInt(x, 16)) : null
}

const luminance = (rgb) => {
  const c = rgb.map((v) => {
    const s = v / 255
    return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
}

/** The same colour made bright enough to see: first turned up, and only then mixed with white. */
const lighten = (rgb, least) => {
  const full = rgb.map((v) => (v * 255) / Math.max(...rgb, 1))
  const step = (from, to, k) => from.map((v, i) => Math.round(v + (to[i] - v) * k))
  let c = rgb
  for (let k = 0; luminance(c) < least && k < 2; k += 0.05) c = k < 1 ? step(rgb, full, k) : step(full, [255, 255, 255], k - 1)
  return c
}

const isBlack = (rgb) => Math.max(...rgb) < 60

const FALLBACK = { 1: [0, 200, 83], 2: [255, 230, 0], 3: [124, 77, 255] }
const NIGHT_INK = '7 11 31'
const CHALK_INK = '248 249 255'
// Dark text reads better than white from this brightness up
const INK_FLIP = 0.187

/** --club-1..3 (accents), --club-ink (text on --club-1), --club-text (the accent as text on the
 *  night background) and --kit / --kit-small (the club's shirt as a background). */
export function clubVars(club) {
  const kit = kitOf(club)
  const colors = (kit ? [kit.a, kit.b, kit.c] : []).concat(club ? [club.color_primary, club.color_secondary, club.color_tertiary] : [])
    .map(hexToRgb).filter(Boolean)
  if (!colors.length) {
    return { '--club-1': FALLBACK[1].join(' '), '--club-2': FALLBACK[2].join(' '), '--club-3': FALLBACK[3].join(' '), '--club-ink': NIGHT_INK, '--club-text': FALLBACK[1].join(' ') }
  }
  const unique = colors.filter((c, i) => colors.findIndex((d) => d.every((v, k) => Math.abs(v - c[k]) < 24)) === i)
  // Black disappears on navy: such a club is led by its next colour. Dark blues and reds are
  // lifted instead, so Chelsea stay blue.
  const lead = unique.find((c) => !isBlack(c)) || [255, 255, 255]
  const rest = unique.filter((c) => c !== lead)
  const c1 = lighten(lead, 0.055)
  const c2 = rest[0] || FALLBACK[2]
  return {
    '--club-1': c1.join(' '),
    '--club-2': c2.join(' '),
    '--club-3': (rest[1] || c2).join(' '),
    '--club-ink': luminance(c1) > INK_FLIP ? NIGHT_INK : CHALK_INK,
    '--club-text': lighten(c1, 0.24).join(' '),
    ...(kit && { '--kit': kitBackground(kit), '--kit-small': kitBackground(kit, 9) }),
  }
}
