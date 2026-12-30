// The creature or object each club is known for, by EA team id: what stands on its crest, or the
// nickname when the crest shows none. Clubs that aren't listed get their own crest as a watermark.
import { SAME_AS } from './kits'

const files = import.meta.glob('../assets/emblems/*.svg', { query: '?url&no-inline', import: 'default', eager: true })

const CLUBS = {
  lion: [2, 12, 97, 86, 66, 116033, 237, 448, 226, 244, 110781, 110500, 33, 819, 181, 132176, 621, 32, 115996, 205, 106, 479, 111657,
    325, 1893, 112606, 116307, 113149, 111395, 101104, 132630, 105035, 113011, 1318, 113002, 1359, 113984, 1325, 1352, 113007, 1334, 131124,
    1330, 1331, 115362, 111111, 1395, 1667],
  'lion-back': [5, 116010, 132706],
  leopard: [111545],
  eagle: [1799, 131725, 1824, 115997, 115841, 72, 234, 131358, 1935, 1843, 110908, 113974, 1826, 531, 327, 278, 393, 112259, 113302, 100632, 1879, 688, 1874, 112372,
    1353, 131877, 1337, 113004, 1322, 1386, 113010, 1391, 111130],
  griffin: [110556, 25, 116002, 110746],
  horse: [94, 23, 1908, 132891, 110907, 113888],
  bull: [54, 112172, 116021, 191, 689, 695, 112472, 114604, 113298],
  wolf: [110, 52, 116282, 347, 2038, 175, 115998, 1516],
  stag: [1795, 1940, 36, 132865, 647],
  lily: [110374, 73, 116034, 110502, 111139, 116308],
  unicorn: [1816],
  cannon: [1, 116009],
  devil: [11, 116012, 131681, 29, 110093, 101099],
  ship: [10, 116017, 1929, 27, 569],
  rooster: [18, 116011, 1804, 1848, 1035, 1335, 113003],
  tower: [7, 116016],
  seahorse: [13, 110915],
  hammer: [19, 116014],
  bee: [1925],
  gull: [1808, 116013],
  ram: [91],
  swan: [1960, 1933],
  owl: [1807, 1920, 110569, 116039],
  sabre: [1794],
  tiger: [1952, 1788, 1970, 607, 111774, 111715, 974],
  rose: [8, 3, 116302],
  elephant: [1800, 113299, 111112],
  fox: [95, 116020, 111448],
  oak: [14, 114161],
  imp: [149],
  locomotive: [1934, 873],
  viking: [142, 300],
  shamrock: [78, 1884, 306, 1355],
  harp: [81],
  dragon: [1947, 1958, 68, 236, 1367],
  bat: [461, 116339],
  crown: [243, 116326, 132704, 449, 457, 116336, 69, 229, 111811, 111065, 114640, 116300, 1363, 113008],
  bear: [240, 116327, 1831, 132589, 231],
  parrot: [452, 131733],
  snake: [131682, 112134],
  goat: [31, 116003],
  skull: [110329],
  hero: [245, 131359],
  anchor: [1041],
  star: [517, 266, 131360, 111462],
  raven: [1013, 1411],
  axe: [111140],
  maple: [111651, 111455, 113000],
  kangaroo: [1415],
  sail: [113146],
  palm: [111114],
}

// Which way each drawing looks; the heraldic beasts left, the icons right
const LEFT = new Set(['lion', 'lion-back', 'leopard', 'griffin'])
const EVEN = new Set(['eagle', 'lily', 'stag', 'fox', 'devil', 'tower', 'owl', 'sabre', 'tiger', 'oak', 'viking', 'shamrock', 'crown', 'skull', 'star', 'axe', 'bat'])

const BY_CLUB = new Map(Object.entries(CLUBS).flatMap(([name, ids]) => ids.map((id) => [id, name])))

/** {src, looks: 'left' | 'right' | null} for a club, or null when it has no figure of its own. */
export function emblemOf(club) {
  const name = BY_CLUB.get(club?.game_id) || BY_CLUB.get(SAME_AS[club?.game_id])
  const src = files[`../assets/emblems/${name}.svg`]
  return src ? { src, looks: EVEN.has(name) ? null : LEFT.has(name) ? 'left' : 'right' } : null
}
