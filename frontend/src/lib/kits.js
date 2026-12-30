// What each club's home shirt looks like. The save only knows three colours per club, so the design
// of the best-known shirts is listed here by EA team id; every other club wears its colours plain.
//
// "pattern first second third": a digit is one of the save's colours (1-3), a word is a fixed one
// for clubs the game has no licence for. First is the body of the shirt.
const INK = { white: '#ffffff', black: '#101010', red: '#c8102e', sky: '#87ceeb', navy: '#14213d', blue: '#0a4fa3' }

const KITS = {
  // Vertical stripes
  241: 'stripes 1 2 3', 240: 'stripes 1 3 2', 44: 'stripes blue black white', 131682: 'stripes blue black white',
  47: 'stripes red black white', 131681: 'stripes red black white', 45: 'stripes 1 2 2', 39: 'stripes 1 2 3', 115845: 'stripes 1 2 3',
  448: 'stripes 1 2', 13: 'stripes 1 2', 106: 'stripes 1 2', 1943: 'stripes 1 2', 1808: 'stripes 1 2', 1925: 'stripes 1 2 3',
  449: 'stripes 1 2', 457: 'stripes 1 2', 463: 'stripes 1 2', 452: 'stripes 1 2', 242: 'stripes 1 2', 326: 'stripes 2 1',
  189: 'stripes 1 2', 1799: 'stripes 1 2', 231: 'stripes 1 2', 236: 'stripes 1 2', 1629: 'stripes 1 3 2', 101085: 'stripes 1 2',
  17: 'stripes 1 2', 1806: 'stripes 1 2', 1794: 'stripes 1 2 3', 1807: 'stripes 1 2', 109: 'stripes 1 2', 1880: 'stripes 1 2 3',
  1032: 'stripes 1 2', 101083: 'stripes 1 2', 110580: 'stripes 1 2', 517: 'stripes 1 2', 1035: 'stripes 1 2', 436: 'stripes 1 2',
  327: 'stripes 1 2', 101100: 'stripes 1 2', 1853: 'stripes 1 2', 1861: 'stripes 1 2', 459: 'stripes 1 2', 467: 'stripes 1 2',
  347: 'stripes 1 2 3', 72: 'stripes 1 2', 110738: 'stripes 1 2', 111708: 'stripes 1 2', 110747: 'stripes 1 2', 1952: 'stripes 1 2',
  100852: 'stripes 1 2', 64: 'stripes 2 1', 1530: 'stripes 1 2', 110062: 'stripes 1 2', 573: 'stripes 1 2', 100888: 'stripes 2 1',
  166: 'stripes 1 2', 607: 'stripes 1 2', 247: 'stripes 1 2', 100632: 'stripes 1 2', 112716: 'stripes 1 2', 101110: 'stripes 1 2',
  110147: 'stripes 1 2', 1013: 'stripes 1 2', 112670: 'stripes 1 2', 111716: 'stripes 1 2', 110953: 'stripes 1 2',
  1939: 'stripes 1 2', 143: 'stripes 1 2', 92: 'stripes 1 2', 82: 'stripes 1 2', 149: 'stripes 1 2', 1917: 'stripes 1 2',
  567: 'stripes 1 2 3', 1369: 'stripes 1 2', 1375: 'stripes 1 2 3',
  // Hoops
  78: 'hoops 1 2', 237: 'hoops 1 2', 15: 'hoops 1 2', 1793: 'hoops 1 2', 1043: 'hoops 1 2', 306: 'hoops 1 2', 110832: 'hoops 1 2',
  // One wide band down the middle, across the chest, or over the shoulder
  245: 'centre 2 1', 73: 'centre 1 2 3',
  1877: 'chest 1 2', 36: 'chest 1 2', 468: 'chest 1 2', 598: 'chest 2 1 3', 1837: 'chest 1 2 red', 101108: 'chest 1 2',
  101084: 'chest 1 2', 112689: 'chest 1 2',
  480: 'sash 1 2', 1876: 'sash 1 2', 569: 'sash 2 1', 111108: 'sash 1 2',
  101088: 'chevron 2 1',
  // Two halves
  325: 'halves 1 2', 246: 'halves 2 1', 1842: 'halves 1 2', 110556: 'halves 1 2', 3: 'halves 1 2', 896: 'halves 1 2',
  101114: 'halves 1 2', 69: 'diagonal 1 2', 1962: 'quarters 1 2', 1328: 'checks 1 2 3',
  // Sleeves in another colour
  1: 'sleeves 1 2', 1896: 'sleeves 1 2', 2: 'sleeves 1 2', 1796: 'sleeves 1 2', 19: 'sleeves 1 2',
  // Plain, where the save leads with the wrong colour or the game with a made-up one
  481: 'plain 2 1', 23: 'plain 2 1 3', 46: 'plain sky white navy', 115841: 'plain sky white navy',
}

// Women's teams wear the club's shirt
export const SAME_AS = {
  116325: 241, 131359: 245, 116327: 240, 116328: 448, 116329: 463, 116336: 457, 116337: 481, 131733: 452, 131720: 242,
  131391: 110832, 116331: 467, 116333: 1853, 116034: 73, 132588: 64, 116280: 45, 116009: 1, 116013: 1808, 116014: 19,
  116015: 2, 131725: 1799, 132865: 36,
}

const paint = (club, key) => INK[key] || [club.color_primary, club.color_secondary, club.color_tertiary][Number(key) - 1]

/** {pattern, a, b, c}: how the club's shirt is drawn, or null when its colours aren't known. */
export function kitOf(club) {
  if (!club?.color_primary) return null
  const [pattern, a, b, c] = (KITS[SAME_AS[club.game_id] ?? club.game_id] || 'plain 1 2 3').split(' ')
  const kit = { pattern, a: paint(club, a), b: paint(club, b) || '#ffffff' }
  return { ...kit, c: (c && paint(club, c)) || kit.b }
}

/** The shirt's design as a CSS background, for banners and cards; `unit` is the width of a stripe. */
export function kitBackground({ pattern, a, b, c }, unit = 26) {
  const solid = `linear-gradient(${a}, ${a})`
  const blocks = `conic-gradient(${b} 25%, ${a} 0 50%, ${b} 0 75%, ${a} 0)`
  return {
    stripes: `repeating-linear-gradient(90deg, ${a} 0 ${unit}px, ${b} ${unit}px ${2 * unit}px)`,
    hoops: `repeating-linear-gradient(180deg, ${a} 0 ${unit}px, ${b} ${unit}px ${2 * unit}px)`,
    centre: `linear-gradient(90deg, ${a} 0 32%, ${c} 32% 34%, ${b} 34% 66%, ${c} 66% 68%, ${a} 68%)`,
    chest: `linear-gradient(180deg, ${a} 0 34%, ${c} 34% 38%, ${b} 38% 62%, ${c} 62% 66%, ${a} 66%)`,
    sash: `linear-gradient(60deg, ${a} 0 42%, ${b} 42% 58%, ${a} 58%)`,
    chevron: `linear-gradient(45deg, ${a} 0 42%, ${b} 42% 58%, ${a} 58%) 0 0 / 50% 100% no-repeat, linear-gradient(-45deg, ${a} 0 42%, ${b} 42% 58%, ${a} 58%) 100% 0 / 50% 100% no-repeat, ${solid}`,
    halves: `linear-gradient(90deg, ${a} 0 50%, ${b} 50%)`,
    diagonal: `linear-gradient(60deg, ${b} 0 50%, ${a} 50%)`,
    quarters: blocks,
    checks: `${blocks} 0 0 / ${2 * unit}px ${2 * unit}px`,
    sleeves: `linear-gradient(90deg, ${b} 0 14%, ${a} 14% 86%, ${b} 86%)`,
    plain: `linear-gradient(115deg, transparent 0 70%, ${b} 70% 73%, transparent 73% 75%, ${c} 75% 76%, transparent 76%), ${solid}`,
  }[pattern]
}
