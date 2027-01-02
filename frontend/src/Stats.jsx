import { useState } from 'react'
import { Link, useOutletContext } from 'react-router-dom'
import { qs, useApi } from './lib/api'
import { formatGameDate, seasonLabel } from './lib/format'
import { ThemeScope } from './components/broadcast'
import Emblem from './components/Emblem'
import { LeagueTable } from './components/matches'
import { ClubCrest, PlayerFace, TrophyImage } from './components/media'
import { RecordRow } from './components/records'
import { Async, EmptyState, Flag, Pick, PillGroup, PositionChip, SectionBanner, Tabs } from './components/ui'

const BOARDS = [
  { stat: 'goals', title: 'Goals', unit: ['goal', 'goals'] },
  { stat: 'assists', title: 'Assists', unit: ['assist', 'assists'] },
  { stat: 'clean_sheets', title: 'Clean sheets', unit: ['clean sheet', 'clean sheets'] },
  { stat: 'avg_rating', title: 'Average rating', unit: ['average rating', 'average rating'] },
  { stat: 'appearances', title: 'Games', unit: ['game', 'games'] },
]
const fmt = (stat, v) => (v === null || v === undefined ? '–' : stat === 'avg_rating' ? Number(v).toFixed(2) : v)

/** Who leads each list, as the straps to switch between them. */
function LeaderStrip({ leaders, chosen, onPick }) {
  return (
    <div role="group" aria-label="Statistic" className="drag-bar flex gap-2 overflow-x-auto xl:grid xl:grid-cols-5 xl:overflow-visible">
      {BOARDS.map((b) => {
        const first = leaders[b.stat]?.[0]
        const on = b.stat === chosen
        return (
          <ThemeScope key={b.stat} club={first?.club} className="w-52 shrink-0 xl:w-auto">
            <button type="button" aria-pressed={on} disabled={!first} onClick={() => onPick(b.stat)}
              className={`group relative isolate flex h-32 w-full flex-col justify-between overflow-hidden rounded-xl p-3 text-left transition disabled:opacity-50 ${on ? '' : 'opacity-80 hover:opacity-100'}`}>
              <span aria-hidden="true" className={`absolute inset-0 -z-20 ${first ? 'stripes' : 'bg-night-800'}`} />
              <span aria-hidden="true" className="absolute inset-0 -z-20 bg-[linear-gradient(100deg,rgb(var(--night)/.94)_35%,rgb(var(--night)/calc(var(--shade,.15)+.15)))]" />
              {first && <PlayerFace key={first.player?.id} gameId={first.player?.game_id} name="" className="absolute -bottom-1 right-0 -z-10 h-24 w-24 !rounded-none text-3xl transition duration-300 group-hover:scale-105" />}
              <span className="font-head text-lg font-bold uppercase leading-none">{b.title}</span>
              <span className="min-w-0 max-w-[60%]">
                <span className="num block text-4xl leading-none text-flood">{first ? fmt(b.stat, first[b.stat]) : '–'}</span>
                <span className="mt-1 block truncate font-head font-bold uppercase leading-tight">{first?.player?.name || 'Nobody yet'}</span>
              </span>
              {on && <span aria-hidden="true" className="absolute inset-0 rounded-xl border-4 border-chalk" />}
            </button>
          </ThemeScope>
        )
      })}
    </div>
  )
}

/** The top of one list: the leader on a poster, everyone chasing them next to it. */
function Race({ board, rows }) {
  const [first, ...rest] = rows
  const value = first[board.stat]
  // Ratings sit close together, so their bars start at 6 to show who is how far off
  const from = board.stat === 'avg_rating' ? 6 : 0
  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
      <ThemeScope club={first.club}>
        <Link to={`/players/${first.player?.id}`} className="group relative isolate flex h-full min-h-80 items-end overflow-hidden rounded-2xl p-5">
          <span aria-hidden="true" className="stripes absolute inset-0 -z-20" />
          <Emblem club={first.club} facing="left" className="absolute -top-[6%] right-0 -z-20 h-[112%] w-1/2 text-white/25" />
          <span aria-hidden="true" className="absolute inset-0 -z-20 bg-[linear-gradient(to_top_right,rgb(var(--night)/.95)_15%,rgb(var(--night)/calc(var(--shade,.15)+.05))_70%)]" />
          <PlayerFace key={first.player?.id} gameId={first.player?.game_id} name="" className="absolute -bottom-1 right-0 -z-10 h-64 w-64 !rounded-none text-8xl transition duration-300 group-hover:scale-[1.03] sm:h-72 sm:w-72" />
          <span className="min-w-0 max-w-[60%]">
            <span className="num block text-8xl leading-none text-flood">{fmt(board.stat, value)}</span>
            <span className="block font-head text-xl font-bold">{board.unit[value === 1 ? 0 : 1]}</span>
            <span className="mt-3 block text-balance font-display text-3xl uppercase leading-none [text-shadow:0_3px_12px_rgb(var(--night)/.9)] sm:text-4xl">{first.player?.name}</span>
            <span className="mt-2.5 flex items-center gap-2"><PositionChip pos={first.player?.position} /><Flag code={first.player?.nation_code} title={first.player?.nationality} className="h-4 w-6" /></span>
            <span className="mt-2 flex items-center gap-2"><ClubCrest club={first.club} name="" className="h-7 w-7 shrink-0" />{first.club?.name || 'No club'}</span>
          </span>
        </Link>
      </ThemeScope>
      <ol start={2} className="overflow-hidden rounded-2xl bg-night-800 py-1">
        {rest.map((r, i) => (
          <li key={r.player?.id ?? i}>
            <ThemeScope club={r.club}>
              <Link to={`/players/${r.player?.id}`} className="group grid grid-cols-[1.75rem_2.75rem_minmax(0,1fr)_auto] items-center gap-x-3 px-3 py-1.5 transition hover:bg-club-1/20 sm:grid-cols-[1.75rem_2.75rem_minmax(0,15rem)_minmax(0,1fr)_4rem] sm:px-4">
                <span className="num text-center text-lg text-chalk-dim">{i + 2}</span>
                <span className="stripes-small flex h-11 w-11 items-end justify-center overflow-hidden rounded-full"><PlayerFace gameId={r.player?.game_id} name="" className="h-11 w-11" /></span>
                <span className="min-w-0">
                  <span className="block truncate font-head text-lg font-extrabold uppercase italic leading-tight group-hover:underline">{r.player?.name}</span>
                  <span className="flex items-center gap-1.5 text-sm text-chalk-dim"><ClubCrest club={r.club} name="" className="h-4 w-4 shrink-0" /><span className="truncate">{r.club?.name || 'No club'}{board.stat !== 'appearances' && r.appearances ? `, ${r.appearances} ${r.appearances === 1 ? 'game' : 'games'}` : ''}</span></span>
                </span>
                <span aria-hidden="true" className="hidden h-2.5 overflow-hidden rounded-full bg-white/10 sm:block"><span className="block h-full rounded-full bg-club-text" style={{ width: `${Math.max(2, ((r[board.stat] - from) / (value - from || 1)) * 100)}%` }} /></span>
                <span className="num text-right text-2xl">{fmt(board.stat, r[board.stat])}</span>
              </Link>
            </ThemeScope>
          </li>
        ))}
        {!rest.length && <li className="p-4 text-chalk-dim">Nobody else on this list yet.</li>}
      </ol>
    </div>
  )
}

const Gender = ({ value, onChange }) => <PillGroup label="Gender" value={value} onChange={onChange} options={[{ value: 0, label: 'Men' }, { value: 1, label: 'Women' }]} />

function Leaderboards({ careerId }) {
  const [season, setSeason] = useState(null)
  const [competition, setCompetition] = useState('')
  const [gender, setGender] = useState(0)
  const [stat, setStat] = useState('goals')
  const state = useApi(`/careers/${careerId}/stats/leaders${qs({ season, competition, gender, limit: 10 })}`)

  return (
    <Async state={state} loadingLabel="Crunching the numbers">
      {(data) => {
        if (!data.seasons.length) {
          return <EmptyState icon="leaderboard" title="No stats tracked yet">The game hands over a season’s stats once that season is over, and forgets them a year later. Sync at least once every season and FC Universe keeps them all.</EmptyState>
        }
        const filled = (b) => data.leaders[b.stat]?.length
        const board = BOARDS.find((b) => b.stat === stat && filled(b)) || BOARDS.find(filled)
        return (
          <div className={`transition-opacity ${state.loading ? 'opacity-60' : ''}`}>
            <div className="mb-5 flex flex-wrap items-center gap-x-5 gap-y-3">
              <Pick label="Season" value={data.season} onChange={(v) => { setSeason(Number(v)); setCompetition('') }} options={data.seasons.map((y) => [y, seasonLabel(y)])} />
              <Pick label="Competition" value={competition} onChange={setCompetition} options={[['', 'All of them'], ...data.competitions.map((c) => [c.id, c.name])]} />
              <Gender value={gender} onChange={setGender} />
            </div>
            {board ? (
              <div className="space-y-4">
                <LeaderStrip leaders={data.leaders} chosen={board.stat} onPick={setStat} />
                <Race key={board.stat} board={board} rows={data.leaders[board.stat]} />
              </div>
            ) : <EmptyState icon="leaderboard" title="Nobody on these lists">Try another competition or season.</EmptyState>}
            <p className="mt-4 max-w-3xl text-sm text-chalk-dim">
              {data.so_far && `This season so far, up to ${formatGameDate(data.so_far)}. `}{data.full_stats
                ? 'Every player in the leagues and cups your game simulates in full. Ratings need 40% of the games to count.'
                : 'For a finished season, FC 26 only keeps the top 20 per stat in each competition, so totals cover the players who made those lists. Sync while a season is on to keep everyone’s.'} Every season you sync is kept here for good.
            </p>
          </div>
        )
      }}
    </Async>
  )
}

const STEP = ['order-2 pt-0', 'order-1 pt-10 sm:pt-16', 'order-3 pt-14 sm:pt-24']
const BLOCK = ['h-32 sm:h-44 bg-flood text-night', 'h-28 sm:h-36 bg-chalk text-night', 'h-24 sm:h-28 bg-tangerine text-night']

/** First, second and third on the steps, each in front of their club's shirt. */
function Podium({ award }) {
  return (
    <section>
      <header className="mb-4 flex items-center gap-4">
        <TrophyImage src={award.icon} name="" className="h-20 w-20 sm:h-24 sm:w-24" />
        <h2 className="text-balance font-display text-4xl font-normal not-italic sm:text-6xl">{award.name}</h2>
      </header>
      <ol className="grid grid-cols-3 items-end gap-1.5 sm:gap-3">
        {award.podium.slice(0, 3).map((e, i) => (
          <li key={e.player?.id ?? i} className={STEP[i]}>
            <ThemeScope club={e.club}>
              <Link to={`/players/${e.player?.id}`} className="group block overflow-hidden rounded-t-2xl">
                <span className="relative isolate flex h-36 items-end justify-center overflow-hidden sm:h-60">
                  <span aria-hidden="true" className="stripes absolute inset-0 -z-10" />
                  <Emblem club={e.club} facing="right" className="absolute -left-[6%] top-0 -z-10 h-full w-3/5 text-white/25" />
                  <span aria-hidden="true" className="absolute inset-0 -z-10 bg-[linear-gradient(to_top,rgb(var(--night)/.75),rgb(var(--night)/var(--shade,.15))_60%)]" />
                  <PlayerFace gameId={e.player?.game_id} name="" className="h-28 w-28 !rounded-none text-4xl transition duration-300 group-hover:scale-105 sm:h-52 sm:w-52 sm:text-7xl" />
                </span>
                <span className={`flex flex-col items-center justify-between px-2 pb-2 pt-3 text-center ${BLOCK[i]}`}>
                  <span className="line-clamp-2 font-head text-base font-extrabold uppercase italic leading-none group-hover:underline sm:text-3xl sm:leading-none">{e.player?.name}</span>
                  <span className="num text-3xl leading-none sm:text-5xl">{i + 1}</span>
                </span>
                <span className="flex items-center justify-center gap-2 bg-night-800 px-2 py-2 text-sm sm:text-base"><ClubCrest club={e.club} name="" className="h-6 w-6 shrink-0" /><span className="truncate">{e.club?.name}</span></span>
              </Link>
            </ThemeScope>
          </li>
        ))}
      </ol>
    </section>
  )
}

const WON_WITH = { 'Golden Boot': ['goals', 'goal'], 'Playmaker of the Season': ['assists', 'assist'], 'Golden Glove': ['clean sheets', 'clean sheet'], 'Player of the Season': ['average', 'average'] }

function AwardList({ title, awards, color }) {
  return (
    <section className="break-inside-avoid pb-8">
      <SectionBanner title={title} color={color} />
      <ol className="overflow-hidden rounded-2xl bg-night-800">
        {awards.map((a) => {
          const won = WON_WITH[a.name]
          const value = Number.isInteger(a.value) ? a.value : a.value?.toFixed(2)
          return <RecordRow key={a.key} player={a.player} club={a.club} label={a.name} note={a.club?.name} value={won ? <>{value} <span className="font-head text-base font-bold text-chalk-dim">{won[a.value === 1 ? 1 : 0]}</span></> : ''} />
        })}
      </ol>
    </section>
  )
}

const COLORS = ['cyan', 'pitch', 'tangerine', 'violet', 'derby', 'flood']

function SeasonAwards({ awards }) {
  const club = awards.filter((a) => a.scope === 'club')
  const leagues = {}
  awards.filter((a) => a.scope === 'league').forEach((a) => { (leagues[a.competition] ||= []).push(a) })
  return (
    <>
      <div className="mb-10 space-y-10">{awards.filter((a) => a.scope === 'world').map((a) => <Podium key={a.key} award={a} />)}</div>
      <div className="gap-8 xl:columns-2">
        {club.length > 0 && <AwardList title="Your club" awards={club} color="club" />}
        {Object.entries(leagues).map(([name, list], i) => <AwardList key={name} title={name} awards={list} color={COLORS[i % COLORS.length]} />)}
      </div>
    </>
  )
}

function Awards({ careerId }) {
  const [season, setSeason] = useState(null)
  const state = useApi(`/careers/${careerId}/awards`)
  return (
    <Async state={state} loadingLabel="Polishing the trophies">
      {(seasons) => {
        if (!seasons.length) return <EmptyState icon="emoji_events" title="No awards handed out yet">Awards are decided once a season finishes, from the stats tracked during it.</EmptyState>
        const shown = seasons.find((s) => s.season_year === season) || seasons[0]
        return (
          <div>
            <div className="mb-8"><Pick label="Season" value={shown.season_year} onChange={(v) => setSeason(Number(v))} options={seasons.map((s) => [s.season_year, s.season_label])} /></div>
            <SeasonAwards awards={shown.awards} />
            <p className="max-w-3xl text-sm text-chalk-dim">The game doesn’t save its award winners, so FC Universe decides them from each season’s numbers: Golden Boot, Playmaker and Golden Glove go to the league leaders, Player of the Season to the best league rating, and the Ballon d’Or weighs goals, assists, clean sheets, rating and the trophies a player won.</p>
          </div>
        )
      }}
    </Async>
  )
}

/** A table of which only the finishing order is known, read down and then across. */
function FinishingOrder({ rows, clubId }) {
  return (
    <ol className="gap-x-6 rounded-2xl bg-night-800 p-2 sm:columns-2">
      {rows.map((r) => (
        <li key={r.club.id} className="break-inside-avoid">
          <Link to={`/clubs/${r.club.id}`} className={`flex items-center gap-3 rounded-lg px-2 py-1.5 transition ${r.club.id === clubId ? 'bg-club-1 text-club-ink' : 'hover:bg-white/10'}`}>
            <span className={`skew-plate flex h-8 w-9 shrink-0 items-center justify-center ${r.position === 1 ? 'bg-flood text-night' : 'bg-night-600 text-chalk'}`}><span className="unskew num text-lg">{r.position ?? '–'}</span></span>
            <ClubCrest club={r.club} name="" className="h-8 w-8 shrink-0" />
            <span className="truncate font-head text-xl font-bold uppercase leading-none">{r.club.name}</span>
          </Link>
        </li>
      ))}
    </ol>
  )
}

function Tables({ careerId, myClubId }) {
  const [season, setSeason] = useState(null)
  const [competition, setCompetition] = useState(null)
  const state = useApi(`/careers/${careerId}/tables${qs({ season, competition_id: competition })}`)
  return (
    <Async state={state} loadingLabel="Printing the tables">
      {(t) => {
        if (!t.seasons.length) return <EmptyState icon="table_chart" title="No tables on file yet">Sync this universe’s save to bring in its league tables.</EmptyState>
        const league = t.competitions.find((c) => c.id === t.competition_id)
        return (
          <div className={`transition-opacity ${state.loading ? 'opacity-60' : ''}`}>
            <div className="mb-6 flex flex-wrap items-center gap-x-5 gap-y-3">
              <Pick label="Season" value={t.season} onChange={(v) => { setSeason(Number(v)); setCompetition(null) }} options={t.seasons.map((y) => [y, seasonLabel(y)])} />
              <Pick label="League" value={t.competition_id ?? ''} onChange={(v) => setCompetition(Number(v))} options={t.competitions.map((c) => [c.id, c.name])} />
            </div>
            <header className="mb-4 flex items-center gap-4">
              <TrophyImage key={league?.id} src={league?.icon} name="" className="h-20 w-20 shrink-0" />
              <h2 className="text-balance font-display text-4xl font-normal not-italic sm:text-5xl">{league?.name} <span className="text-chalk-dim">{t.season_label}</span></h2>
            </header>
            {t.final_positions_only ? <FinishingOrder rows={t.rows} clubId={myClubId} /> : <LeagueTable rows={t.rows} clubId={myClubId} />}
            {t.final_positions_only && <p className="mt-3 max-w-3xl text-sm text-chalk-dim">Only final positions for {t.season_label}: this save was first synced after that season ended. Seasons you sync while they are being played keep their full table.</p>}
            {t.points_before_end && !t.final_positions_only && <p className="mt-3 max-w-3xl text-sm text-chalk-dim">The clubs are in the order {t.season_label} finished in. Games and points are from your last sync during that season, so they don’t add up to it. Sync just before a season ends to keep the full table.</p>}
          </div>
        )
      }}
    </Async>
  )
}

export default function Stats() {
  const { career } = useOutletContext()
  const [tab, setTab] = useState('leaders')
  if (!career) return <EmptyState icon="public" title="No universe selected" />
  return (
    <div>
      <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <h1 className="font-display text-giant font-normal not-italic">Stats centre</h1>
        <Tabs
          label="Stats sections"
          value={tab}
          onChange={setTab}
          tabs={[
            { id: 'leaders', label: 'Leaderboards', icon: 'leaderboard' },
            { id: 'tables', label: 'Tables', icon: 'table_chart' },
            { id: 'awards', label: 'Awards', icon: 'emoji_events' },
          ]}
        />
      </header>
      {tab === 'leaders' && <Leaderboards key={career.id} careerId={career.id} />}
      {tab === 'tables' && <Tables key={career.id} careerId={career.id} myClubId={career.team?.id} />}
      {tab === 'awards' && <Awards key={career.id} careerId={career.id} />}
    </div>
  )
}
