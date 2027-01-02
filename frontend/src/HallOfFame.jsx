import { useState } from 'react'
import { Link, useOutletContext } from 'react-router-dom'
import { useApi } from './lib/api'
import { formatFee, formatGameDate, surname } from './lib/format'
import { PitchLines, ThemeScope } from './components/broadcast'
import Emblem from './components/Emblem'
import KitShirt from './components/KitShirt'
import { MatchRow } from './components/matches'
import { ClubCrest, PlayerFace, TrophyImage } from './components/media'
import { Async, EmptyState, Flag, Icon, PositionChip, SectionBanner } from './components/ui'

const plural = (n, one) => `${n} ${one}${n === 1 ? '' : 's'}`
const span = (seasons) => (seasons.length > 1 ? `${seasons[0]} to ${seasons[seasons.length - 1]}` : seasons[0])
const list = (names) => (names.length > 1 ? `${names.slice(0, -1).join(', ')} and ${names[names.length - 1]}` : names[0])

/** Formations to choose from, each as a little tactics board. */
function Formations({ formations, chosen, onPick }) {
  return (
    <div role="group" aria-label="Formation" className="grid grid-cols-5 gap-1.5 sm:gap-2">
      {formations.map((f) => {
        const on = f.name === chosen
        return (
          <button key={f.name} type="button" aria-pressed={on} onClick={() => onPick(f.name)}
            className={`flex flex-col items-center gap-1.5 rounded-xl px-1 pb-1.5 pt-2 transition ${on ? 'bg-flood text-night' : 'bg-night-800 text-chalk hover:bg-night-700'}`}>
            <svg aria-hidden="true" viewBox="0 0 50 60" className="h-14 w-12 rounded">
              <rect width="50" height="60" fill="#0b7a3b" />
              <path d="M0 30H50M15 0V9H35V0M15 60V51H35V60" fill="none" stroke="#fff" strokeOpacity=".45" />
              {f.spots.map((s, i) => <circle key={i} cx={s.left / 2} cy={s.top * 0.6} r="3.2" fill="#fff" />)}
            </svg>
            <span className="num text-sm leading-none sm:text-base">{f.name}</span>
          </button>
        )
      })}
    </div>
  )
}

function Pitch({ spots, people, chosen, onPick }) {
  return (
    <div role="group" aria-label="Best eleven" className="grass-up relative aspect-[5/6] overflow-hidden rounded-2xl">
      <PitchLines upright />
      {spots.map((s) => {
        const p = people[s.player_id]
        if (!p) return null
        const on = s.player_id === chosen
        return (
          <ThemeScope key={s.player_id} club={p.club}>
            <button type="button" aria-pressed={on} aria-label={`${p.name}, ${s.position}, ${p.club.name}`} onClick={() => onPick(s.player_id)}
              style={{ left: `${s.left}%`, top: `${s.top}%` }}
              className="group absolute flex w-[23%] -translate-x-1/2 -translate-y-1/2 flex-col items-center transition-[left,top] duration-500 ease-out">
              <span className={`stripes-small flex aspect-square w-[62%] items-end justify-center overflow-hidden rounded-full shadow-[0_6px_14px_rgb(0_0_0/.45)] ring-[3px] transition duration-200 group-hover:scale-110 ${on ? 'scale-110 ring-flood' : 'ring-chalk'}`}>
                <PlayerFace gameId={p.game_id} name="" className="h-full w-full !rounded-none text-base sm:text-2xl" />
              </span>
              <span className={`relative -mt-2 max-w-full truncate rounded px-1.5 py-0.5 font-head text-sm font-extrabold uppercase leading-tight sm:px-2.5 sm:text-lg ${on ? 'bg-flood text-night' : 'bg-chalk text-night'}`}>{surname(p.name)}</span>
            </button>
          </ThemeScope>
        )
      })}
    </div>
  )
}

/** What the chosen player did for you, on the shirt they did it in. */
function Plaque({ p }) {
  const numbers = [
    ['Games', p.appearances], p.position === 'GK' ? ['Clean sheets', p.clean_sheets] : ['Goals', p.goals], ['Assists', p.assists], ['Average rating', p.avg_rating?.toFixed(2)],
  ].filter(([, v]) => v !== null && v !== undefined)
  return (
    <ThemeScope club={p.club} className="flex flex-1 flex-col overflow-hidden rounded-2xl bg-night-800">
      <div className="relative isolate flex min-h-64 flex-1 items-end overflow-hidden p-5 sm:min-h-72">
        <span aria-hidden="true" className="stripes absolute inset-0 -z-10" />
        <Emblem club={p.club} facing="left" className="absolute -top-[6%] right-[2%] -z-10 h-[112%] w-1/2 text-white/25" />
        <span aria-hidden="true" className="absolute inset-0 -z-10 bg-[linear-gradient(100deg,rgb(var(--night)/.94)_25%,rgb(var(--night)/calc(var(--shade,.15)+.05))_80%)]" />
        <PlayerFace key={p.id} gameId={p.game_id} name="" className="absolute -bottom-1 right-0 -z-10 h-56 w-56 !rounded-none text-7xl sm:h-64 sm:w-64" />
        <div className="min-w-0 max-w-[58%]">
          <ClubCrest club={p.club} name="" className="mb-3 h-14 w-14" />
          <h3 className="text-balance font-display text-4xl font-normal not-italic leading-none [text-shadow:0_3px_12px_rgb(var(--night)/.9)] sm:text-5xl">{p.name}</h3>
          <div className="mt-3 flex items-center gap-2"><PositionChip pos={p.position} /><Flag code={p.nation_code} title={p.nationality} className="h-4 w-6" /></div>
        </div>
      </div>
      {numbers.length > 0 && (
        <dl className="grid auto-cols-fr grid-flow-col border-t border-white/10 bg-black/40 text-center">
          {numbers.map(([k, v]) => (
            <div key={k} className="flex flex-col-reverse justify-end px-1 py-3">
              <dt className="text-sm leading-tight text-chalk-dim">{k}</dt>
              <dd className="num text-3xl sm:text-4xl">{v}</dd>
            </div>
          ))}
        </dl>
      )}
      <div className="space-y-4 p-5">
        <ul className="space-y-1.5">
          {p.spells.map((s, i) => <li key={i} className="flex items-center gap-2.5"><ClubCrest club={s.club} name="" className="h-6 w-6 shrink-0" /><span><strong className="font-semibold">{s.club.name}</strong> <span className="text-chalk-dim">{span(s.seasons)}</span></span></li>)}
        </ul>
        {(p.trophies.length > 0 || p.awards.length > 0) && (
          <ul aria-label="Won with you" className="flex flex-wrap gap-x-5 gap-y-2">
            {p.trophies.map((t) => <li key={t.name} className="flex items-center gap-1.5"><TrophyImage src={t.icon} name="" className="h-8 w-8 !text-2xl" /><span>{t.count > 1 && <span className="num text-flood">{t.count}× </span>}{t.name}</span></li>)}
            {p.awards.map((a) => <li key={a.name + a.season_label} className="flex items-center gap-1.5 text-flood"><Icon name="military_tech" fill className="text-2xl" />{a.name}</li>)}
          </ul>
        )}
        {!numbers.length && <p className="text-chalk-dim">No stats on file from their seasons with you. They earned this by being there and by what they won.</p>}
        <Link to={`/players/${p.id}`} className="inline-flex min-h-11 items-center gap-1 font-head text-lg font-bold uppercase text-flood hover:underline">Player page <Icon name="arrow_forward" className="text-xl" /></Link>
      </div>
    </ThemeScope>
  )
}

function BestEleven({ hall }) {
  const [formation, setFormation] = useState(hall.formation)
  const [picked, setPicked] = useState(hall.star)
  const { spots } = hall.formations.find((f) => f.name === formation)
  const inTeam = (id) => spots.some((s) => s.player_id === id)
  const chosen = [picked, hall.star].find(inTeam) ?? spots.find((s) => s.player_id)?.player_id
  return (
    <section>
      <SectionBanner title="Your best eleven" />
      <div className="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]">
        <Pitch spots={spots} people={hall.people} chosen={chosen} onPick={setPicked} />
        <div className="flex flex-col gap-4">
          <Formations formations={hall.formations} chosen={formation} onPick={setFormation} />
          {chosen && <Plaque p={hall.people[chosen]} />}
        </div>
      </div>
      <p className="mt-3 text-sm text-chalk-dim">Picked on games, goals, assists, clean sheets, match ratings, trophies and awards in the seasons they played for you.</p>
    </section>
  )
}

/** One shirt per club, hung on a rail like in a clubhouse. */
function ShirtWall({ legends, people }) {
  return (
    <section>
      <SectionBanner title="The greatest at every club" color="tangerine" />
      <div className="drag-bar overflow-x-auto">
        <ol className="relative flex w-max min-w-full justify-around gap-3 pt-5">
          <li aria-hidden="true" className="absolute inset-x-0 top-2 h-2 rounded-full bg-[linear-gradient(#e7ecf5,#8d97ad)]" />
          {legends.map((l) => {
            const p = people[l.player_id]
            const did = [l.goals > 0 && plural(l.goals, 'goal'), l.goals < 5 && l.clean_sheets > 0 && plural(l.clean_sheets, 'clean sheet'), l.goals < 5 && !l.clean_sheets && l.appearances > 0 && plural(l.appearances, 'game')].filter(Boolean)
            return (
              <li key={l.club.id} className="w-52 shrink-0">
                <Link to={`/players/${p.id}`} className="group flex flex-col items-center text-center">
                  <svg aria-hidden="true" viewBox="0 0 60 30" className="-mb-3 h-8 w-16"><path d="M30 14V8a5 5 0 1 0-5-5M30 14L4 28H56Z" fill="none" stroke="#c3cbdb" strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round" /></svg>
                  <KitShirt club={l.club} name={surname(p.name)} number={p.number} className="h-48 w-48 origin-top drop-shadow-[0_16px_16px_rgb(0_0_0/.5)] transition duration-300 group-hover:rotate-2" />
                  <span className="mt-2 font-head text-2xl font-extrabold uppercase italic leading-none group-hover:underline">{p.name}</span>
                  <span className="mt-1.5 flex items-center gap-1.5"><ClubCrest club={l.club} name="" className="h-5 w-5" />{l.club.name}</span>
                  <span className="text-sm text-chalk-dim">{[span(l.seasons), ...did].join(', ')}</span>
                </Link>
              </li>
            )
          })}
        </ol>
      </div>
    </section>
  )
}

const TOTALS = { goals: 'Most goals', assists: 'Most assists', appearances: 'Most games', clean_sheets: 'Most clean sheets', trophies: 'Most trophies', awards: 'Most awards' }
const SINGLES = { goals: 'Goals', assists: 'Assists', clean_sheets: 'Clean sheets', avg_rating: 'Average rating', overall: 'Highest overall', growth: 'Most improved' }
const order = (names, rows) => Object.keys(names).map((k) => rows.find((r) => r.key === k)).filter(Boolean)

function RecordRow({ player, club, label, note, value, name }) {
  const row = (
    <>
      <span className="stripes-small flex h-14 w-14 shrink-0 items-end justify-center overflow-hidden rounded-full ring-2 ring-club-1"><PlayerFace gameId={player?.game_id} name="" className="h-14 w-14" /></span>
      <span className="min-w-0 flex-1">
        <span className="block text-sm text-chalk-dim">{label}</span>
        <span className="block truncate font-head text-xl font-extrabold uppercase italic leading-tight group-hover:underline">{player?.name || name}</span>
        <span className="flex min-w-0 items-center gap-1.5 text-sm"><ClubCrest club={club} name="" className="h-4 w-4 shrink-0" /><span className="truncate">{note}</span></span>
      </span>
      <span className="num shrink-0 text-3xl text-flood sm:text-4xl">{value}</span>
    </>
  )
  const style = 'group flex items-center gap-3 px-4 py-2.5'
  return (
    <li className="border-t border-white/5 first:border-t-0">
      <ThemeScope club={club}>{player ? <Link to={`/players/${player.id}`} className={`${style} transition hover:bg-club-1/20`}>{row}</Link> : <div className={style}>{row}</div>}</ThemeScope>
    </li>
  )
}

function Records({ hall }) {
  const { people, signing, sale } = hall
  const totals = order(TOTALS, hall.totals), singles = order(SINGLES, hall.single_seasons)
  if (!totals.length && !singles.length && !signing && !sale) return null
  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-8 xl:grid-cols-2">
      {totals.length > 0 && (
        <section>
          <SectionBanner title="All their seasons with you" color="pitch" />
          <ol className="overflow-hidden rounded-2xl bg-night-800">
            {totals.map((r) => {
              const p = people[r.player_id]
              return <RecordRow key={r.key} player={p} club={p.club} label={TOTALS[r.key]} note={list([...new Set(p.spells.map((s) => s.club.name))])} value={r.value} />
            })}
          </ol>
        </section>
      )}
      {(singles.length > 0 || signing || sale) && (
        <section>
          <SectionBanner title="In a single season" color="cyan" />
          <ol className="overflow-hidden rounded-2xl bg-night-800">
            {singles.map((r) => (
              <RecordRow key={r.key} player={people[r.player_id]} club={r.club} label={SINGLES[r.key]}
                note={r.key === 'growth' ? `${r.club.name}, from ${r.from} to ${r.to}` : [r.club.name, r.season_label].filter(Boolean).join(', ')}
                value={r.key === 'avg_rating' ? r.value.toFixed(2) : r.key === 'growth' ? `+${r.value}` : r.value} />
            ))}
          </ol>
        </section>
      )}
      {(signing || sale) && (
        <section className="xl:col-span-2">
          <SectionBanner title="Record transfers" color="violet" />
          <ol className="grid grid-cols-[minmax(0,1fr)] overflow-hidden rounded-2xl bg-night-800 md:grid-cols-[repeat(2,minmax(0,1fr))]">
            {signing && <RecordRow player={signing.player} name={signing.name} club={signing.to_club} label="Most expensive signing" note={`${signing.to_club?.name}, ${signing.season_label}`} value={formatFee(signing.fee)} />}
            {sale && <RecordRow player={sale.player} name={sale.name} club={sale.from_club} label="Biggest sale" note={`From ${sale.from_club?.name}, ${sale.season_label}`} value={formatFee(sale.fee)} />}
          </ol>
        </section>
      )}
    </div>
  )
}

const SEASONS = {
  trophies: ['Most trophies', (v) => v], wins: ['Most wins', (v) => v], win_rate: ['Best win rate', (v) => `${v}%`],
  goals: ['Most goals scored', (v) => v], defence: ['Fewest conceded per game', (v) => v.toFixed(2)],
}

function Seasons({ rows }) {
  return (
    <section>
      <SectionBanner title="Your best seasons" color="flood" />
      <ol className="overflow-hidden rounded-2xl bg-night-800">
        {order(SEASONS, rows).map((r) => (
          <li key={r.key} className="border-t border-white/5 first:border-t-0">
            <ThemeScope club={r.club}>
              <Link to={`/career?season=${r.chapter}`} className="group relative isolate flex items-center gap-4 overflow-hidden py-3 pl-28 pr-4 transition hover:bg-white/5">
                <span aria-hidden="true" className="stripes absolute inset-y-0 left-0 -z-10 w-24 [clip-path:polygon(0_0,100%_0,calc(100%-1rem)_100%,0_100%)]" />
                <ClubCrest club={r.club} name="" className="absolute left-5 top-1/2 h-12 w-12 -translate-y-1/2" />
                <span className="min-w-0 flex-1">
                  <span className="block text-sm text-chalk-dim">{SEASONS[r.key][0]}</span>
                  <span className="block font-head text-xl font-extrabold uppercase italic leading-tight group-hover:underline">{r.club.name} {r.season_label}</span>
                  {r.trophies.length > 0 && <span className="mt-1 flex flex-wrap gap-1.5">{r.trophies.map((t) => <TrophyImage key={t.name} src={t.icon} name={t.name} className="h-9 w-9 !text-3xl" />)}</span>}
                </span>
                <span className="num text-4xl text-flood">{SEASONS[r.key][1](r.value)}</span>
              </Link>
            </ThemeScope>
          </li>
        ))}
      </ol>
    </section>
  )
}

const MATCHES = { win: 'Biggest win', loss: 'Heaviest defeat', goals: 'Most goals in a match' }

function Matches({ results }) {
  const runs = [['Longest winning run', results.winning], ['Longest unbeaten run', results.unbeaten]].filter(([, r]) => r)
  return (
    <section>
      <SectionBanner title="Matches to remember" color="derby" />
      <ul className="space-y-4">
        {results.matches.map((m) => (
          <li key={m.key}>
            <h3 className="mb-1.5 font-head text-lg font-bold normal-case not-italic">{MATCHES[m.key]} <span className="font-semibold text-chalk-dim">{m.season_label}</span></h3>
            <ul><MatchRow f={m.match} clubId={m.club_id} competition /></ul>
          </li>
        ))}
      </ul>
      {runs.length > 0 && (
        <dl className="mt-4 grid grid-cols-[repeat(auto-fit,minmax(12rem,1fr))] overflow-hidden rounded-2xl bg-night-800">
          {runs.map(([label, r]) => (
            <div key={label} className="flex flex-col p-4">
              <dt className="text-sm text-chalk-dim">{label}</dt>
              <dd><span className="num text-4xl text-flood">{r.length}</span> <span className="font-head text-xl font-bold">matches</span><span className="mt-0.5 block text-sm">{formatGameDate(r.from)} to {formatGameDate(r.to)}</span></dd>
            </div>
          ))}
        </dl>
      )}
      <p className="mt-3 text-sm text-chalk-dim">From the results on file: {list(results.covered)}.</p>
    </section>
  )
}

function Hall({ hall, career }) {
  const gaps = hall.without_stats.map((s) => `${s.club} ${s.season_label}`)
  const notes = [
    gaps.length > 0 && `No player stats are on file for ${list(gaps)}, because ${gaps.length > 1 ? 'those seasons were' : 'that season was'} over before the save was synced. Players count there for being in the squad and for what they won.`,
    hall.half_seasons && 'Where you joined or left a club mid-season, its player stats cover the whole season.',
    career.game_version === 'FC 26' && 'Finished FC 26 seasons only keep players who made a competition’s top 20, so some numbers are on the low side.',
  ].filter(Boolean)
  return (
    <div className="space-y-12">
      <header>
        <h1 className="font-display text-giant font-normal not-italic">Hall of fame</h1>
        <p className="mt-2 text-lg text-chalk-dim">The best of {hall.manager_name ? `${hall.manager_name}’s ` : ''}{plural(hall.years, 'season')} at {plural(hall.clubs, 'club')}</p>
      </header>
      <BestEleven hall={hall} />
      {hall.legends.length > 1 && <ShirtWall legends={hall.legends} people={hall.people} />}
      <Records hall={hall} />
      <div className={`grid grid-cols-[minmax(0,1fr)] gap-8 ${hall.results ? 'xl:grid-cols-2' : ''}`}>
        <Seasons rows={hall.seasons} />
        {hall.results && <Matches results={hall.results} />}
      </div>
      {notes.length > 0 && <ul className="max-w-3xl space-y-1.5 text-sm text-chalk-dim">{notes.map((n) => <li key={n}>{n}</li>)}</ul>}
    </div>
  )
}

export default function HallOfFame() {
  const { career } = useOutletContext()
  const state = useApi(career ? `/careers/${career.id}/hall-of-fame` : null)
  if (!career) return <EmptyState icon="public" title="No universe selected" />
  return (
    <Async state={state} loadingLabel="Engraving the names">
      {(hall) => (hall.star
        ? <Hall key={career.id} hall={hall} career={career} />
        : <EmptyState icon="stars" title="The walls are still empty">Play some matches, save and sync. The first names go up after that.</EmptyState>)}
    </Async>
  )
}
