import { useState } from 'react'
import { Link, useOutletContext, useSearchParams } from 'react-router-dom'
import { qs, useApi } from './lib/api'
import { GK_GROUP, GROUPS, avg } from './lib/attributes'
import { playerName } from './lib/format'
import { ThemeScope } from './components/broadcast'
import Emblem from './components/Emblem'
import { Loader } from './components/Loading'
import { ClubCrest, PlayerFace, TrophyImage } from './components/media'
import SuggestBar from './components/SuggestBar'
import { EmptyState, ErrorState, Flag, Icon, PositionChip, SectionBanner } from './components/ui'

const sum = (list) => list.reduce((a, b) => a + b, 0)

/** What a player has done in this career, out of their profile. */
function careerOf({ stats, career_totals: totals, cabinets, growth }) {
  const played = stats.filter((s) => s.appearances)
  const rated = played.filter((s) => s.avg_rating)
  return {
    appearances: played.length ? totals.appearances : null,
    goals: played.length ? totals.goals : null,
    assists: played.length ? totals.assists : null,
    clean_sheets: played.length ? totals.clean_sheets : null,
    rating: rated.length ? sum(rated.map((s) => s.avg_rating * s.appearances)) / sum(rated.map((s) => s.appearances)) : null,
    trophies: sum(cabinets.flatMap((c) => c.trophies.flatMap((t) => t.seasons.filter((s) => !s.real).length))),
    growth: growth.length > 1 ? growth.at(-1).overall - growth[0].overall : null,
  }
}

function Half({ state, right }) {
  const p = state.data?.player
  return (
    <ThemeScope club={p?.club} className={`relative min-w-0 overflow-hidden ${right ? 'match-half-right' : 'match-half-left'} ${p ? '' : 'bg-night-800'}`}>
      {p && (
        <>
          <span aria-hidden="true" className="stripes absolute inset-0" />
          <Emblem club={p.club} facing={right ? 'left' : 'right'} className={`absolute top-1/2 h-[120%] w-1/2 -translate-y-1/2 text-white/30 ${right ? 'right-[2%]' : 'left-[2%]'}`} />
          <span aria-hidden="true" className="absolute inset-0 bg-[linear-gradient(to_top,rgb(var(--night)/.96)_18%,rgb(var(--night)/calc(var(--shade,.15)+.1))_62%,rgb(var(--night)/var(--shade,.15)))]" />
        </>
      )}
      <div className={`relative flex h-full min-h-72 flex-col items-center justify-end px-3 pb-5 pt-16 text-center sm:min-h-[26rem] sm:pb-7 sm:pt-6 ${right ? 'pl-7 sm:pl-14' : 'pr-7 sm:pr-14'}`}>
        {p ? (
          <>
            <PlayerFace key={p.id} gameId={p.game_id} name="" className="h-32 w-32 !rounded-none text-5xl sm:h-60 sm:w-60 sm:text-8xl" />
            <h2 className="relative -mt-3 text-balance font-display text-2xl font-normal not-italic leading-none [overflow-wrap:anywhere] [text-shadow:0_3px_12px_rgb(var(--night))] sm:-mt-6 sm:text-5xl">
              <Link to={`/players/${p.id}`} className="hover:underline">{playerName(p)}</Link>
            </h2>
            <div className="mt-3 flex flex-wrap items-center justify-center gap-x-3 gap-y-1.5">
              <PositionChip pos={p.position} />
              <Flag code={p.nation_code} title={p.nationality} className="h-4 w-6" />
              {p.age && <span>{p.age} years</span>}
              <span className="flex min-w-0 items-center gap-1.5"><ClubCrest club={p.club} name="" className="h-6 w-6 shrink-0" />{p.club?.name || 'Free agent'}</span>
            </div>
          </>
        ) : state.loading ? <Loader label="Warming up" /> : <p className="my-auto flex flex-col items-center gap-2 font-head text-xl font-bold uppercase text-chalk-dim sm:text-3xl"><Icon name="person_add" className="text-6xl" />Pick a player</p>}
      </div>
    </ThemeScope>
  )
}

/** One number against the other, with a bar growing each way from the middle. */
function Duel({ label, a, b, low = 0, high = 99, show = (v) => v }) {
  const has = (v) => v !== null && v !== undefined
  const side = (v, other, left) => {
    const wins = has(v) && (!has(other) || v > other), level = v === other
    return {
      text: `num text-2xl leading-none sm:text-3xl ${left ? 'text-left' : 'text-right'} ${wins ? 'text-flood' : level ? '' : 'text-chalk-dim'}`,
      bar: <span className={`flex h-2.5 flex-1 overflow-hidden bg-white/10 ${left ? 'justify-end rounded-l-full' : 'rounded-r-full'}`}><span className={`h-full transition-[width] duration-700 ease-out ${wins ? 'bg-flood' : 'bg-chalk-dim'}`} style={{ width: has(v) ? `${Math.max(2, Math.min(100, ((v - low) / (high - low || 1)) * 100))}%` : 0 }} /></span>,
    }
  }
  const left = side(a, b, true), right = side(b, a, false)
  return (
    <li className="grid grid-cols-[3.5rem_minmax(0,1fr)_3.5rem] items-center gap-x-2 px-4 py-2 sm:grid-cols-[4.5rem_minmax(0,1fr)_4.5rem]">
      <span className={left.text}>{has(a) ? show(a) : '–'}</span>
      <span className="min-w-0">
        <span className="mb-1 block truncate text-center font-head text-lg font-bold uppercase leading-none">{label}</span>
        <span aria-hidden="true" className="flex gap-1">{left.bar}{right.bar}</span>
      </span>
      <span className={right.text}>{has(b) ? show(b) : '–'}</span>
    </li>
  )
}

const Duels = ({ children }) => <ul className="divide-y divide-white/5 overflow-hidden rounded-2xl bg-night-800 py-1">{children}</ul>

function Honours({ data, right }) {
  return (
    <ul aria-label={`Biggest honours of ${playerName(data.player)}`} className={`space-y-2 ${right ? 'text-right' : ''}`}>
      {data.highlights.map((h) => (
        <li key={h.title} className={`flex items-center gap-2.5 ${right ? 'flex-row-reverse' : ''}`}>
          {h.icon ? <TrophyImage src={h.icon} name="" className="h-10 w-10 shrink-0" /> : <Icon name={h.kind === 'individual' ? 'military_tech' : 'trophy'} fill className="w-10 shrink-0 text-center text-3xl text-flood" />}
          <span className="min-w-0 leading-tight">{h.count > 1 && <span className="num text-lg text-flood">{h.count}× </span>}{h.title}</span>
        </li>
      ))}
      {!data.highlights.length && <li className="text-chalk-dim">No silverware yet</li>}
    </ul>
  )
}

function Face2Face({ a, b }) {
  const keepers = [a, b].filter((x) => x.player.position === 'GK').length
  const groups = keepers === 2 ? [GK_GROUP, GROUPS[5]] : keepers ? [...GROUPS, GK_GROUP] : GROUPS
  const all = groups.flatMap((g) => g.keys.map(([k]) => [a.player[k] ?? 0, b.player[k] ?? 0]))
  const ahead = [all.filter(([x, y]) => x > y).length, all.filter(([x, y]) => y > x).length]
  const best = ahead[0] >= ahead[1] ? [a, ahead[0]] : [b, ahead[1]]
  const ca = careerOf(a), cb = careerOf(b)
  const most = (k) => Math.max(ca[k] || 0, cb[k] || 0)
  const played = ca.appearances || cb.appearances
  const signed = (n) => (n > 0 ? `+${n}` : n)
  return (
    <div className="mt-10 space-y-10">
      <div className="grid grid-cols-[minmax(0,1fr)] gap-8 xl:grid-cols-2">
        <section>
          <SectionBanner title="Who’s better at what" color="pitch" />
          <Duels>
            {groups.map((g) => <Duel key={g.title} label={g.title} a={avg(a.player, g.keys)} b={avg(b.player, g.keys)} low={20} />)}
            <Duel label="Potential" a={a.player.potential} b={b.player.potential} low={20} />
          </Duels>
          <p className="mt-3 text-chalk-dim">{ahead[0] === ahead[1] ? `Level: ${ahead[0]} attributes each.` : `${playerName(best[0].player)} is ahead in ${best[1]} of ${all.length} attributes.`}</p>
        </section>
        <div className="space-y-8">
        <section>
          <SectionBanner title="In this career" color="cyan" />
          {played ? (
            <Duels>
              <Duel label="Games" a={ca.appearances} b={cb.appearances} high={most('appearances')} />
              <Duel label="Goals" a={ca.goals} b={cb.goals} high={most('goals')} />
              <Duel label="Assists" a={ca.assists} b={cb.assists} high={most('assists')} />
              {keepers > 0 && <Duel label="Clean sheets" a={ca.clean_sheets} b={cb.clean_sheets} high={most('clean_sheets')} />}
              <Duel label="Average rating" a={ca.rating} b={cb.rating} low={5} high={9} show={(v) => v.toFixed(2)} />
              <Duel label="Trophies" a={ca.trophies} b={cb.trophies} high={most('trophies')} />
              {(ca.growth !== null || cb.growth !== null) && <Duel label="Rating gained" a={ca.growth} b={cb.growth} high={Math.max(10, most('growth'))} show={signed} />}
            </Duels>
          ) : <p className="rounded-2xl bg-night-800 p-5 text-chalk-dim">No games on file for either of them yet. The numbers arrive when you sync a save they have played in.</p>}
        </section>
        <section>
          <SectionBanner title="Biggest honours" color="flood" />
          <div className="grid grid-cols-2 gap-6 rounded-2xl bg-night-800 p-5">
            <Honours data={a} />
            <Honours data={b} right />
          </div>
        </section>
        </div>
      </div>

      <section>
        <SectionBanner title="Every attribute" color="tangerine" />
        <div className="gap-x-8 md:columns-2 2xl:columns-3">
          {groups.map((g) => (
            <div key={g.title} className="mb-6 break-inside-avoid">
              <h3 className="mb-2 text-2xl">{g.title}</h3>
              <Duels>{g.keys.map(([k, label]) => <Duel key={k} label={label} a={a.player[k]} b={b.player[k]} />)}</Duels>
            </div>
          ))}
        </div>
      </section>
    </div>
  )
}

/** Your own players to put in the empty half, the same position first. */
function QuickPicks({ careerId, against, onPick }) {
  const { data } = useApi(`/careers/${careerId}/players${qs({ my_club: true, position: against?.position, limit: 9 })}`)
  const list = (data || []).filter((p) => p.id !== against?.id).slice(0, 8)
  if (!list.length) return null
  return (
    <section className="mt-8">
      <h2 className="mb-3 text-2xl">{against ? `Your other ${against.position}s` : 'From your squad'}</h2>
      <ul className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {list.map((p) => (
          <li key={p.id}>
            <ThemeScope club={p.club}>
              <button type="button" onClick={() => onPick(p.id)} className="flex w-full items-center gap-3 rounded-xl bg-night-800 p-2 text-left transition hover:bg-club-1/30">
                <span className="stripes-small flex h-14 w-14 shrink-0 items-end justify-center overflow-hidden rounded-full"><PlayerFace gameId={p.game_id} name="" className="h-14 w-14" /></span>
                <span className="min-w-0 flex-1 font-head text-lg font-bold uppercase leading-none">{playerName(p)}<span className="num mt-1 block text-xl text-flood">{p.overall}</span></span>
              </button>
            </ThemeScope>
          </li>
        ))}
      </ul>
    </section>
  )
}

function Picker({ careerId, label, onPick }) {
  const [term, setTerm] = useState('')
  return <SuggestBar careerId={careerId} only="player" value={term} onChange={setTerm} onPick={(s) => { setTerm(''); onPick(s.id) }} label={label} placeholder="Player" />
}

export default function Compare() {
  const { career } = useOutletContext()
  const [params, setParams] = useSearchParams()
  const ids = { a: params.get('a'), b: params.get('b') }
  const url = (id) => (career && id ? `/careers/${career.id}/players/${id}/profile` : null)
  const a = useApi(url(ids.a)), b = useApi(url(ids.b))
  if (!career) return <EmptyState icon="public" title="No universe selected" />

  const put = (slots) => setParams(Object.fromEntries(Object.entries({ ...ids, ...slots }).filter(([, id]) => id)), { replace: true })
  // While another player loads, the old one's numbers must not stand under the new name
  const ready = (s, id) => s.data && !s.loading && String(s.data.player.id) === id
  const both = ready(a, ids.a) && ready(b, ids.b)
  const failed = a.error || b.error
  const empty = !ids.a ? 'a' : !ids.b ? 'b' : null
  const other = empty === 'a' ? b : a
  return (
    <div>
      <h1 className="mb-6 font-display text-giant font-normal not-italic">Head to head</h1>
      <div className="mb-4 grid grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] items-center gap-2">
        <Picker careerId={career.id} label="Player on the left" onPick={(id) => put({ a: id })} />
        <button type="button" disabled={!ids.a && !ids.b} onClick={() => put({ a: ids.b, b: ids.a })} aria-label="Swap sides" title="Swap sides" className="flex h-11 w-11 items-center justify-center rounded-lg bg-night-700 transition hover:bg-night-600 disabled:opacity-40"><Icon name="swap_horiz" className="text-2xl" /></button>
        <Picker careerId={career.id} label="Player on the right" onPick={(id) => put({ b: id })} />
      </div>
      {failed && <div className="mb-4"><ErrorState error={failed} /></div>}
      <div className="relative grid grid-cols-2 overflow-hidden rounded-2xl bg-chalk">
        <Half state={ids.a ? { ...a, data: ready(a, ids.a) ? a.data : null } : {}} />
        <Half state={ids.b ? { ...b, data: ready(b, ids.b) ? b.data : null } : {}} right />
        {both && (
          <div className="pointer-events-none absolute inset-x-0 top-4 flex flex-col items-center gap-2 sm:top-1/2 sm:-translate-y-1/2">
            <span className="skew-plate bg-night px-4 py-2 shadow-2xl sm:px-8 sm:py-3">
              <span className="unskew flex items-baseline gap-3 font-display text-4xl leading-none tabular-nums sm:gap-5 sm:text-7xl">
                <span className={a.data.player.overall > b.data.player.overall ? 'text-flood' : ''}>{a.data.player.overall}</span>
                <span className={b.data.player.overall > a.data.player.overall ? 'text-flood' : ''}>{b.data.player.overall}</span>
              </span>
            </span>
            <span className="skew-plate bg-flood px-3 py-1 text-night"><span className="unskew block font-head text-sm font-extrabold uppercase sm:text-lg">Overall</span></span>
          </div>
        )}
      </div>
      {both && <Face2Face a={a.data} b={b.data} />}
      {empty && !other.loading && <QuickPicks key={empty} careerId={career.id} against={other.data?.player} onPick={(id) => put({ [empty]: id })} />}
    </div>
  )
}
