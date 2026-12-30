import { useId } from 'react'
import { kitOf } from '../lib/kits'

const BODY = 'M86 18C96 40 144 40 154 18L176 27L180 90V222C140 230 100 230 60 222V90L64 27Z'
const SLEEVES = 'M64 27L12 74L40 110L60 92ZM176 27L228 74L200 110L180 92Z'
const COLLAR = 'M84 17C94 44 146 44 156 17L149 15C140 34 100 34 91 15Z'

const brightness = (hex) => {
  const n = parseInt(hex.slice(1), 16)
  return (((n >> 16) & 255) * 0.299 + ((n >> 8) & 255) * 0.587 + (n & 255) * 0.114)
}

function Design({ pattern, b, c }) {
  const bars = (n, draw) => Array.from({ length: n }, (_, i) => i % 2 === 1 && draw(i))
  switch (pattern) {
    case 'stripes': return bars(7, (i) => <rect key={i} x={60 + (i * 120) / 7} width={120 / 7} height="240" fill={b} />)
    case 'hoops': return bars(9, (i) => <rect key={i} y={18 + i * 24} width="240" height="24" fill={b} />)
    case 'centre': return <><rect x="94" width="52" height="240" fill={c} /><rect x="98" width="44" height="240" fill={b} /></>
    case 'chest': return <><rect y="78" width="240" height="60" fill={c} /><rect y="84" width="240" height="48" fill={b} /></>
    case 'sash': return <path d="M56 30L92 14L190 176V236Z" fill={b} />
    case 'chevron': return <path d="M56 40L120 112L184 40V76L120 148L56 76Z" fill={b} />
    case 'halves': return <rect x="120" width="120" height="240" fill={b} />
    case 'diagonal': return <path d="M60 0H240V240Z" fill={b} />
    case 'quarters': return <><rect x="120" width="120" height="118" fill={b} /><rect y="118" width="120" height="122" fill={b} /></>
    case 'checks': return Array.from({ length: 60 }, (_, i) => (i % 6 + Math.floor(i / 6)) % 2 === 0
      && <rect key={i} x={60 + (i % 6) * 20} y={14 + Math.floor(i / 6) * 22} width="20" height="22" fill={b} />)
    default: return null
  }
}

/** The back of the club's home shirt, with a player's name and number on it. */
export default function KitShirt({ club, name, number, className = '' }) {
  const id = useId()
  const kit = kitOf(club)
  if (!kit) return null
  const { pattern, a, b, c } = kit
  const sleeve = pattern === 'sleeves' ? b : pattern === 'hoops' || pattern === 'checks' ? b : a
  // On a patterned back the print gets a thick edge in the opposite shade, like the real thing
  const busy = !['plain', 'sleeves'].includes(pattern)
  const light = busy ? (brightness(a) + brightness(b)) / 2 < 150 : brightness(a) < 150
  const [fill, edge] = light ? ['#ffffff', '#0b1026'] : ['#0b1026', '#ffffff']
  const print = { fill, stroke: busy ? edge : 'none', strokeWidth: 5, strokeLinejoin: 'round', paintOrder: 'stroke', textAnchor: 'middle', fontFamily: 'Anton, sans-serif' }
  const label = name?.toUpperCase()
  return (
    <svg viewBox="0 0 240 240" role="img" aria-label={`${club.name} shirt${name ? `, ${name}${number ? ` ${number}` : ''}` : ''}`} className={className}>
      <defs>
        <clipPath id={`${id}b`}><path d={BODY} /></clipPath>
        <linearGradient id={`${id}s`} x1="0" x2="1" y1="0" y2=".25">
          <stop offset="0" stopColor="#000" stopOpacity=".28" /><stop offset=".3" stopColor="#fff" stopOpacity=".12" />
          <stop offset=".62" stopColor="#000" stopOpacity="0" /><stop offset="1" stopColor="#000" stopOpacity=".34" />
        </linearGradient>
      </defs>
      <path d={SLEEVES} fill={sleeve} />
      <path d="M12 74L40 110L46 104.500L19 67.500ZM228 74L200 110L194 104.500L221 67.500Z" fill={sleeve === b ? a : b} />
      <path d={BODY} fill={a} />
      <g clipPath={`url(#${id}b)`}><Design pattern={pattern} b={b} c={c} /></g>
      <path d={`${BODY}${SLEEVES}`} fill={`url(#${id}s)`} />
      <path d="M64 27L60 90M176 27L180 90" stroke="#000" strokeOpacity=".25" strokeWidth="1.500" />
      <path d={COLLAR} fill={pattern === 'plain' ? b : c} />
      {label && <text {...print} x="120" y="78" fontSize="20" letterSpacing="1" textLength={label.length > 9 ? 98 : undefined} lengthAdjust="spacingAndGlyphs">{label}</text>}
      {number && <text {...print} x="120" y="176" fontSize="92">{number}</text>}
    </svg>
  )
}
