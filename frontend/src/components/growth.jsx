import { useLayoutEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { useApi } from '../lib/api'
import { formatGameDate } from '../lib/format'
import { PlayerFace } from './media'
import { PillGroup, PositionChip, SectionBanner } from './ui'

const asDate = (n) => new Date(Math.floor(n / 10000), (Math.floor(n / 100) % 100) - 1, n % 100)
const monthYear = (date) => asDate(date).toLocaleDateString(undefined, { month: 'short', year: 'numeric' })
const signed = (n) => (n > 0 ? `+${n}` : n < 0 ? `−${-n}` : '±0')

// Over a year between two ratings: whatever happened in between wasn't synced
const isGap = (a, b) => b.date - a.date > 10000

/** Width of an element in pixels, so chart text stays one size on every screen. */
function useWidth() {
  const ref = useRef(null)
  const [width, setWidth] = useState(0)
  useLayoutEffect(() => {
    setWidth(Math.round(ref.current.getBoundingClientRect().width))
    const observer = new ResizeObserver(([entry]) => setWidth(Math.round(entry.contentRect.width)))
    observer.observe(ref.current)
    return () => observer.disconnect()
  }, [])
  return [ref, width]
}

function RatingLine({ points, potential, width }) {
  const [at, setAt] = useState(null) // index of the point being read
  const h = 260, top = 26, bottom = 30, left = 34, right = 20
  const times = points.map((p) => asDate(p.date).getTime())
  const ratings = points.map((p) => p.overall)
  const low = Math.floor((Math.min(...ratings) - 2) / 5) * 5
  const high = Math.min(100, Math.ceil((Math.max(...ratings, potential || 0) + 1) / 5) * 5)
  const span = times.at(-1) - times[0]
  const x = (t) => left + ((t - times[0]) / span) * (width - left - right)
  const y = (v) => top + ((high - v) / (high - low)) * (h - top - bottom)
  const grid = []
  for (let v = low; v <= high; v += high - low > 30 ? 10 : 5) grid.push(v)

  // A tick where each season starts, as many as fit side by side
  const first = new Date(times[0]).getFullYear()
  const summers = Array.from({ length: new Date(times.at(-1)).getFullYear() - first + 1 }, (_, i) => first + i)
    .filter((year) => { const t = new Date(year, 6, 1).getTime(); return t >= times[0] && t <= times.at(-1) })
  const every = Math.ceil(summers.length / Math.max(1, Math.floor((width - left - right) / 54)))
  const ticks = summers.length > 1
    ? summers.filter((_, i) => i % every === 0).map((year) => [new Date(year, 6, 1).getTime(), year])
    : [[times[0], monthYear(points[0].date)], [times.at(-1), monthYear(points.at(-1).date)]]

  const line = points.map((p, i) => `${x(times[i])},${y(p.overall)}`).join(' ')
  const end = points.length - 1
  const read = (e) => {
    const box = e.currentTarget.getBoundingClientRect()
    const px = e.clientX - box.left
    setAt(times.reduce((best, t, i) => (Math.abs(x(t) - px) < Math.abs(x(times[best]) - px) ? i : best), 0))
  }
  const onKeyDown = (e) => {
    const step = { ArrowLeft: -1, ArrowRight: 1 }[e.key]
    if (!step) return
    e.preventDefault()
    setAt((i) => Math.max(0, Math.min(end, (i ?? end) + step)))
  }
  const text = { fontFamily: 'Barlow Condensed', fontWeight: 700, fontSize: 14 }
  const shown = at === null ? null : points[at]
  const change = at ? points[at].overall - points[at - 1].overall : 0

  return (
    <div className="relative">
      <svg
        width={width} height={h} tabIndex={0} role="img" className="block touch-pan-y rounded-lg"
        aria-label={`Rating from ${ratings[0]} in ${monthYear(points[0].date)} to ${ratings[end]} in ${monthYear(points[end].date)}. Use the arrow keys to read each date.`}
        onPointerMove={read} onPointerDown={read} onPointerLeave={() => setAt(null)}
        onFocus={() => setAt((i) => i ?? end)} onBlur={() => setAt(null)} onKeyDown={onKeyDown}
      >
        {grid.map((v) => (
          <g key={v}>
            <line x1={left} x2={width - right} y1={y(v)} y2={y(v)} stroke="rgb(255 255 255 / .1)" />
            <text x={left - 8} y={y(v) + 5} textAnchor="end" {...text} fill="rgb(var(--chalk-dim))">{v}</text>
          </g>
        ))}
        {ticks.map(([t, label], i) => (
          <text key={label} x={x(t)} y={h - 8} textAnchor={i === 0 && x(t) < left + 30 ? 'start' : x(t) > width - right - 30 ? 'end' : 'middle'} {...text} fill="rgb(var(--chalk-dim))">{label}</text>
        ))}
        {potential > ratings[end] && (
          <g>
            <line x1={left} x2={width - right} y1={y(potential)} y2={y(potential)} stroke="rgb(var(--chalk-dim))" strokeWidth="1.5" strokeDasharray="6 4" />
            <text x={left + 4} y={y(potential) - 7} {...text} fill="rgb(var(--chalk))">Potential {potential}</text>
          </g>
        )}
        <polygon points={`${x(times[0])},${y(low)} ${line} ${x(times[end])},${y(low)}`} fill="rgb(var(--club-text) / .12)" />
        {shown && <line x1={x(times[at])} x2={x(times[at])} y1={top} y2={h - bottom} stroke="rgb(255 255 255 / .5)" />}
        {points.slice(1).map((p, i) => (
          <line key={p.date} x1={x(times[i])} y1={y(ratings[i])} x2={x(times[i + 1])} y2={y(p.overall)} stroke="rgb(var(--club-text))" strokeWidth="2.5" strokeLinecap="round" strokeDasharray={isGap(points[i], p) ? '2 7' : undefined} />
        ))}
        {points.map((p, i) => (
          <circle key={p.date} cx={x(times[i])} cy={y(p.overall)} r={i === at ? 7 : 5} fill="rgb(var(--club-text))" stroke="rgb(var(--night-800))" strokeWidth="2" />
        ))}
      </svg>
      {shown && (
        <div
          className="pointer-events-none absolute top-0 z-10 whitespace-nowrap rounded-lg bg-night px-3 py-1.5 shadow-xl ring-1 ring-white/20"
          style={x(times[at]) > width / 2 ? { right: width - x(times[at]) + 12 } : { left: x(times[at]) + 12 }}
          role="status"
        >
          <span className="num text-2xl">{shown.overall}</span>
          {change !== 0 && <span className="ml-2 font-head font-bold">{signed(change)}</span>}
          <span className="block text-sm text-chalk-dim">{formatGameDate(shown.date)}</span>
        </div>
      )}
    </div>
  )
}

/** A player's rating over the career, one dot for every date it is known. */
export function GrowthChart({ points, potential }) {
  const [ref, width] = useWidth()
  const from = points[0], to = points.at(-1)
  const gain = to ? to.overall - from.overall : 0
  return (
    <section className="panel p-5">
      <SectionBanner title="Growth" color="club" />
      <div ref={ref}>
        {points.length > 1 ? (
          <>
            <p className="mb-3 flex flex-wrap items-baseline gap-x-3">
              <span className="num text-5xl">{signed(gain)}</span>
              <span className="text-chalk-dim">{gain ? `${from.overall} to ${to.overall}` : `Still ${to.overall}`} since {monthYear(from.date)}</span>
            </p>
            {width > 0 && <RatingLine points={points} potential={potential} width={width} />}
            {points.some((p, i) => i && isGap(points[i - 1], p)) && <p className="mt-2 text-sm text-chalk-dim">Dotted where no save was synced for over a year, so the steps in between aren’t known.</p>}
            <details className="mt-2 text-sm text-chalk-dim">
              <summary className="w-fit cursor-pointer hover:text-chalk">Every rating</summary>
              <table className="mt-2 w-full max-w-sm text-left">
                <thead className="sr-only"><tr><th scope="col">Date</th><th scope="col">Rating</th><th scope="col">Change</th></tr></thead>
                <tbody>
                  {points.map((p, i) => (
                    <tr key={p.date} className="odd:bg-white/5">
                      <td className="px-2 py-1">{formatGameDate(p.date)}</td>
                      <td className="num px-2 py-1 text-right text-lg text-chalk">{p.overall}</td>
                      <td className="num px-2 py-1 text-right text-lg">{i ? signed(p.overall - points[i - 1].overall) : ''}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </details>
          </>
        ) : <p className="text-chalk-dim">{to ? `Rated ${to.overall} in ${monthYear(to.date)}. ` : ''}The line starts once a later save is synced.</p>}
      </div>
    </section>
  )
}

/** Where a player's rating was and is, on the scale the whole list shares. */
function Climb({ from, to, low, high }) {
  const at = (v) => `${((v - low) / (high - low || 1)) * 100}%`
  return (
    <span aria-hidden="true" className="relative mx-2 block h-3">
      <span className="absolute inset-x-0 top-1/2 h-px bg-white/15" />
      <span className="absolute top-1/2 h-1 -translate-y-1/2 bg-club-text" style={{ left: at(from), width: `calc(${at(to)} - ${at(from)})` }} />
      <span className="absolute top-1/2 h-3 w-3 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-club-text bg-night-800" style={{ left: at(from) }} />
      <span className="absolute top-1/2 h-3 w-3 -translate-x-1/2 -translate-y-1/2 rounded-full bg-club-text" style={{ left: at(to) }} />
    </span>
  )
}

/** The players of a club who came on the most, this season or since the career began. */
export function MostImproved({ careerId, clubId, title = 'Most improved' }) {
  const { data } = useApi(`/careers/${careerId}/clubs/${clubId}/growth`)
  const [picked, setPicked] = useState(null)
  if (!data) return null
  const risers = (span) => data.players.filter((r) => r[span]?.gain > 0)
    .sort((a, b) => b[span].gain - a[span].gain || b.player.overall - a.player.overall).slice(0, 9)
  const lists = { season: risers('season'), career: risers('career') }
  if (!lists.season.length && !lists.career.length) return null
  // Early in a season hardly anyone has grown yet
  const span = picked || (lists.season.length >= 3 ? 'season' : 'career')
  const [best, ...rest] = lists[span]
  const low = Math.min(...lists[span].map((r) => r[span].overall)), high = Math.max(...lists[span].map((r) => r.player.overall))
  return (
    <section>
      <SectionBanner
        title={title} color="club"
        right={<PillGroup label="Since when" value={span} onChange={setPicked} options={[{ value: 'season', label: 'This season' }, { value: 'career', label: 'Whole career' }]} />}
      />
      {best ? (
        <div className={`grid grid-cols-[minmax(0,1fr)] gap-3 ${rest.length ? 'lg:grid-cols-[20rem_minmax(0,1fr)]' : ''}`}>
          <Link to={`/players/${best.player.id}`} className="group relative isolate flex min-h-60 items-end overflow-hidden rounded-2xl p-4">
            <span aria-hidden="true" className="stripes absolute inset-0 -z-10" />
            <span aria-hidden="true" className="absolute inset-0 -z-10 bg-[linear-gradient(100deg,rgb(var(--night)/.94)_35%,rgb(var(--night)/calc(var(--shade,.15)+.1)))]" />
            <PlayerFace gameId={best.player.game_id} name="" className="absolute -bottom-1 right-0 -z-10 h-52 w-52 !rounded-none transition duration-300 group-hover:scale-105" />
            <span className="min-w-0 max-w-[55%]">
              <span className="num block text-7xl leading-none text-flood">{signed(best[span].gain)}</span>
              <span className="mt-2 block font-head text-3xl font-extrabold uppercase italic leading-none">{best.player.name}</span>
              <span className="mt-1 block text-sm">{best[span].overall} to {best.player.overall} since {monthYear(best[span].date)}</span>
            </span>
          </Link>
          {rest.length > 0 && (
            <ol className="self-start rounded-2xl bg-night-800 p-2">
              {rest.map((r) => (
                <li key={r.player.id}>
                  <Link to={`/players/${r.player.id}`} title={`${r[span].overall} to ${r.player.overall} since ${monthYear(r[span].date)}`} className="grid grid-cols-[2.5rem_minmax(0,1fr)_auto_3rem] items-center gap-x-3 rounded-lg px-2 py-1 hover:bg-white/5 sm:grid-cols-[2.5rem_minmax(0,13rem)_minmax(0,1fr)_5rem_3rem]">
                    <PlayerFace gameId={r.player.game_id} name="" className="h-10 w-10" />
                    <span className="flex min-w-0 items-center gap-2">
                      <span className="truncate font-head text-lg font-bold uppercase leading-none">{r.player.name}</span>
                      <PositionChip pos={r.player.position} className="hidden sm:inline-flex" />
                    </span>
                    <span className="hidden sm:block"><Climb from={r[span].overall} to={r.player.overall} low={low} high={high} /></span>
                    <span className="num text-right text-lg text-chalk-dim">{r[span].overall} <span className="sr-only">to</span><span aria-hidden="true">→</span> <span className="text-chalk">{r.player.overall}</span></span>
                    <span className="num text-right text-2xl text-flood">{signed(r[span].gain)}</span>
                  </Link>
                </li>
              ))}
            </ol>
          )}
        </div>
      ) : <p className="text-chalk-dim">Nobody has gone up a rating {span === 'season' ? 'this season yet' : 'since the career began'}.</p>}
    </section>
  )
}
