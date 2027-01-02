import { ThemeScope } from './broadcast'
import { ClubCrest } from './media'

const MOVE = [[34, 104], [96, 42], [150, 120], [214, 52], [289, 84]]

/** A one-two up the pitch that ends in the net, over and over. */
function PassingMove({ className = '' }) {
  return (
    <svg aria-hidden="true" viewBox="0 0 320 168" className={`passing-move ${className}`}>
      <g fill="none" stroke="rgb(255 255 255 / .4)" strokeWidth="1.5">
        <rect x="14" y="10" width="280" height="148" />
        <path d="M154 10V158M14 46H52V122H14M294 46H256V122H294" />
        <circle cx="154" cy="84" r="22" />
      </g>
      <path className="pm-net" d="M294 66H308V102H294M298 66V102M303 66V102M294 75H308M294 84H308M294 93H308" fill="none" stroke="rgb(var(--chalk))" strokeWidth="1.5" />
      <polyline className="pm-trail" points={MOVE.map((p) => p.join(',')).join(' ')} pathLength="100" fill="none" stroke="rgb(var(--flood))" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
      {MOVE.slice(0, 4).map(([x, y], i) => (
        <g key={i} className="pm-player" style={{ '--at': `${i * 0.528}s` }}>
          <circle cx={x} cy={y} r="8.5" fill="rgb(var(--club-1))" stroke="rgb(var(--chalk))" strokeWidth="2" />
        </g>
      ))}
      <circle className="pm-ball" r="4.5" fill="#fff" stroke="rgb(var(--night))" strokeWidth="1.5" />
    </svg>
  )
}

export function Loader({ label = 'Loading' }) {
  return (
    <div role="status" className="flex flex-col items-center gap-4 py-20">
      <div className="grass w-full max-w-sm overflow-hidden rounded-2xl">
        <PassingMove className="block w-full" />
      </div>
      <span className="font-head text-2xl font-extrabold uppercase italic">{label}</span>
    </div>
  )
}

function Floodlight({ right }) {
  return (
    <svg aria-hidden="true" viewBox="0 0 400 620" className={`absolute top-0 h-[72vh] max-w-[48vw] ${right ? 'right-0 -scale-x-100' : 'left-0'}`} preserveAspectRatio="xMinYMin meet">
      <defs>
        <linearGradient id={`beam${right ? 'r' : 'l'}`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#fff" stopOpacity=".42" /><stop offset=".8" stopColor="#fff" stopOpacity="0" />
        </linearGradient>
      </defs>
      <path className="boot-beam" d="M36 62L150 40L400 560L130 620Z" fill={`url(#beam${right ? 'r' : 'l'})`} />
      <path d="M84 120L66 620M104 118L116 620M80 220L108 300M108 220L74 300M76 340L112 430M112 340L70 430" stroke="rgb(var(--night-600))" strokeWidth="5" fill="none" />
      <g transform="rotate(-11 90 80)">
        <rect x="26" y="34" width="132" height="90" rx="6" fill="rgb(var(--night-700))" />
        {Array.from({ length: 12 }, (_, i) => (
          <circle key={i} className="boot-lamp" style={{ animationDelay: `${0.12 + ((i * 5) % 12) * 0.055}s` }} cx={45 + (i % 4) * 31} cy={51 + Math.floor(i / 4) * 28} r="10.5" fill="#fffbe0" />
        ))}
      </g>
    </svg>
  )
}

/** Shown while the app starts: the ground you were last at, with the floodlights coming on. */
export function BootScreen({ last }) {
  return (
    <ThemeScope club={last?.club} className="boot relative isolate flex min-h-screen flex-col items-center overflow-hidden bg-night px-4">
      <div className="club-wash absolute inset-0 -z-10" aria-hidden="true" />
      <Floodlight />
      <Floodlight right />
      <div className="relative z-10 mt-[15vh] flex flex-col items-center text-center">
        {last?.club && <ClubCrest club={last.club} name="" className="mb-5 h-24 w-24 sm:h-32 sm:w-32" />}
        <h1 className="font-display text-mega font-normal not-italic">FC Universe</h1>
        <p role="status" className="mt-4 font-head text-2xl font-extrabold uppercase italic">
          {last ? `${last.club.name}, ${last.season}` : 'Floodlights on'}
        </p>
      </div>
      <div className="boot-pitch" aria-hidden="true"><div className="grass"><PassingMove className="block w-full" /></div></div>
    </ThemeScope>
  )
}
