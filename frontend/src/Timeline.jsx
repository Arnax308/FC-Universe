import { useEffect, useState } from 'react'
import { Link, useOutletContext } from 'react-router-dom'
import { qs, useApi } from './lib/api'
import { ordinal } from './lib/format'
import { ThemeScope } from './components/broadcast'
import { AwardCard } from './components/awards'
import { DealRow } from './components/deals'
import Emblem from './components/Emblem'
import { ClubCrest, PlayerFace, TrophyImage } from './components/media'
import { Async, EmptyState, PillGroup, RatingBadge, SectionBanner, Tabs } from './components/ui'

/** The season in one line: silverware first, otherwise where it ended. */
function headline(c) {
  const won = c.trophies.map((t) => t.name)
  if (won.length) return `Won the ${won.length > 1 ? `${won.slice(0, -1).join(', ')} and ${won[won.length - 1]}` : won[0]}`
  if (c.left_midseason) return `Left after ${c.matches} matches`
  if (!c.matches) return 'Ready for kick-off'
  if (!c.position) return `${c.wins} wins in ${c.matches}`
  return c.is_current ? `${ordinal(c.position)} in the league so far` : `Finished ${ordinal(c.position)}`
}

/** A season's front page: the shirts you were in charge of, cut along the slant when you moved. */
function Cover({ season }) {
  const two = season.spells.length > 1
  if (!season.spells.length) return <h2 className="font-display text-giant font-normal not-italic">{season.season_label}</h2>
  return (
    <div className="relative overflow-hidden rounded-2xl bg-chalk">
      <div className={two ? 'grid sm:grid-cols-2' : ''}>
        {season.spells.slice(0, 2).map((c, i) => (
          <ThemeScope key={c.id} club={c.club} className={`relative isolate min-h-64 overflow-hidden sm:min-h-[22rem] ${two ? (i ? 'sm:match-half-right' : 'sm:match-half-left') : ''}`}>
            <div aria-hidden="true" className="stripes absolute inset-0 -z-10" />
            <div aria-hidden="true" className="absolute inset-0 -z-10 bg-[linear-gradient(to_top,rgb(var(--night)/.96)_8%,rgb(var(--night)/calc(var(--shade,.15)+.4))_45%,rgb(var(--night)/var(--shade,.15)))]" />
            <Emblem club={c.club} facing={i ? 'left' : 'right'} className={`absolute -top-[8%] -z-10 h-[116%] w-1/2 text-white/35 ${two && !i ? 'left-[20%]' : 'right-[6%]'}`} />
            <div className={`flex h-full min-h-64 flex-col justify-end gap-3 p-5 pt-24 sm:min-h-[22rem] sm:p-8 sm:pt-24 ${two && i ? 'sm:items-end sm:pl-16 sm:text-right' : 'sm:pr-16'}`}>
              {c.trophies.length > 0 && <div className="flex flex-wrap gap-4">{c.trophies.map((t) => <TrophyImage key={t.name} src={t.icon} name="" className="h-24 w-24 sm:h-32 sm:w-32" />)}</div>}
              <div className={`flex items-center gap-4 ${two && i ? 'sm:flex-row-reverse' : ''}`}>
                <ClubCrest club={c.club} name="" className="h-14 w-14 shrink-0 sm:h-20 sm:w-20" />
                <div className="min-w-0">
                  <h3 className="text-balance font-display text-3xl font-normal not-italic leading-none [text-shadow:0_3px_14px_rgb(var(--night)/.8)] sm:text-5xl"><Link to={`/clubs/${c.club.id}`} className="hover:underline">{c.club.name}</Link></h3>
                  <p className="mt-1.5 font-head text-xl font-bold leading-tight sm:text-2xl">{headline(c)}</p>
                </div>
              </div>
              {c.matches > 0 && <p className="num text-xl"><span className="text-pitch">{c.wins}W</span> <span className="text-flood">{c.draws}D</span> <span className="text-[#ff6b88]">{c.losses}L</span></p>}
            </div>
          </ThemeScope>
        ))}
      </div>
      <div className={`absolute top-0 flex ${two ? 'left-0 sm:left-1/2 sm:-translate-x-1/2' : 'left-0'}`}>
        <div className="skew-plate -ml-3 bg-night px-7 py-3"><h2 className="unskew font-display text-3xl font-normal not-italic leading-none sm:text-5xl">{season.season_label}</h2></div>
      </div>
    </div>
  )
}

function More({ all, count, onClick }) {
  return <button type="button" onClick={onClick} className="mt-5 min-h-11 rounded-lg bg-night-700 px-4 font-head font-bold uppercase hover:bg-night-600">{all ? 'Show fewer' : `Show all ${count}`}</button>
}

function Champions({ list }) {
  const [all, setAll] = useState(false)
  return (
    <section>
      <SectionBanner title="Who won what" color="flood" />
      <ul className="grid grid-cols-2 gap-x-4 gap-y-6 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-6">
        {(all ? list : list.slice(0, 12)).map((t) => (
          <li key={`${t.name}-${t.club.id}`}>
            <ThemeScope club={t.club}>
              <Link to={`/clubs/${t.club.id}`} className="group flex flex-col items-center text-center">
                <span className="relative flex h-32 w-full items-end justify-center">
                  <span aria-hidden="true" className={`absolute inset-x-0 bottom-0 h-16 -skew-x-12 overflow-hidden ${t.mine ? 'ring-2 ring-flood' : ''}`}><span className="stripes-small absolute -inset-x-6 inset-y-0 skew-x-12" /><span className="absolute inset-0 bg-[linear-gradient(to_top,rgb(var(--night)/.85),rgb(var(--night)/calc(var(--shade,.15)+.15)))]" /></span>
                  <TrophyImage src={t.icon} name="" className="relative mb-2 h-28 w-28 transition duration-300 group-hover:-translate-y-1.5" />
                </span>
                <span className="mt-2 flex items-center gap-1.5 font-head text-lg font-extrabold uppercase italic leading-none group-hover:underline"><ClubCrest club={t.club} name="" className="h-6 w-6 shrink-0" />{t.club.name}</span>
                <span className="mt-1 text-sm leading-tight text-chalk-dim">{t.name}</span>
              </Link>
            </ThemeScope>
          </li>
        ))}
      </ul>
      {list.length > 12 && <More all={all} count={list.length} onClick={() => setAll(!all)} />}
    </section>
  )
}

function BallonDor({ award }) {
  const [, ...rest] = award.podium
  return (
    <ThemeScope club={award.club}>
      <section className="relative isolate overflow-hidden rounded-2xl">
        <div aria-hidden="true" className="stripes absolute inset-0 -z-10" />
        <div aria-hidden="true" className="absolute inset-0 -z-10 bg-[linear-gradient(95deg,rgb(var(--night)/.96)_35%,rgb(var(--night)/calc(var(--shade,.15)+.1)))]" />
        <PlayerFace gameId={award.player.game_id} name="" className="absolute -bottom-1 right-0 -z-10 h-44 w-44 !rounded-none sm:right-[6%] sm:h-72 sm:w-72" />
        <div className="flex min-h-60 max-w-[70%] flex-col justify-end gap-2 p-5 sm:min-h-72 sm:p-8">
          <TrophyImage src={award.icon} name="" className="h-20 w-20 sm:h-28 sm:w-28" />
          <h3 className="font-display text-4xl font-normal not-italic leading-none sm:text-6xl"><Link to={`/players/${award.player.id}`} className="hover:underline">{award.player.name}</Link></h3>
          <p className="font-head text-xl font-bold">{award.name}{award.club && `, ${award.club.name}`}</p>
          {rest.length > 0 && <p className="text-chalk-dim">Ahead of {rest.map((e) => e.player?.name).join(' and ')}</p>}
        </div>
      </section>
    </ThemeScope>
  )
}

function Deals({ title, deals, careerId, color, children }) {
  return (
    <section>
      <SectionBanner title={title} color={color} />
      <ul className="grid gap-2">{deals.map((d) => <DealRow key={d.id} deal={d} careerId={careerId} compact />)}</ul>
      {children}
    </section>
  )
}

function Dugout({ list }) {
  const [all, setAll] = useState(false)
  return (
    <section>
      <SectionBanner title="In the dugout" color="pitch" />
      <ul className="grid gap-x-8 md:grid-cols-2">
        {(all ? list : list.slice(0, 8)).map((d, i) => (
          <li key={i} className="flex items-center gap-3 border-b border-white/10 py-2.5"><ClubCrest club={d.club} name="" className="h-9 w-9 shrink-0" /><span>{d.text}</span></li>
        ))}
      </ul>
      {list.length > 8 && <More all={all} count={list.length} onClick={() => setAll(!all)} />}
    </section>
  )
}

function Farewells({ list }) {
  return (
    <section>
      <SectionBanner title="Farewells" color="pink" />
      <ul className="grid grid-cols-3 gap-4 sm:grid-cols-5 lg:grid-cols-8">
        {list.slice(0, 16).map((p, i) => (
          <li key={p.id || i} className="flex flex-col items-center text-center">
            <span className="relative"><PlayerFace gameId={p.game_id} name="" className="h-20 w-20 rounded-full bg-night-700 grayscale" /><span className="absolute -bottom-1 -right-1"><RatingBadge value={p.overall} size="sm" /></span></span>
            {p.id ? <Link to={`/players/${p.id}`} className="mt-2 font-head text-base font-bold uppercase leading-none hover:underline">{p.name}</Link> : <span className="mt-2 text-sm">{p.name}</span>}
          </li>
        ))}
      </ul>
      {list.length > 16 && <p className="mt-3 text-chalk-dim">And {list.length - 16} more hung up their boots.</p>}
    </section>
  )
}

function Season({ season: s, careerId }) {
  const listed = s.awards.slice(0, 8)
  return (
    <section id={`season-${s.year}`} className="scroll-mt-40 space-y-10 border-b-4 border-night-700 pb-14 last:border-0">
      <Cover season={s} />
      {s.champions.length > 0 && <Champions list={s.champions} />}
      {s.ballon_dor && <BallonDor award={s.ballon_dor} />}
      {listed.length > 0 && <section><SectionBanner title="Awards where you were" color="violet" /><ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">{listed.map((a) => <AwardCard key={a.key} a={a} />)}</ul></section>}
      {(s.your_deals.length > 0 || s.deals.length > 0) && (
        <div className="grid grid-cols-[minmax(0,1fr)] gap-8 xl:grid-cols-2">
          {s.your_deals.length > 0 && <Deals title="Your business" deals={s.your_deals} careerId={careerId} color="club" />}
          {s.deals.length > 0 && <Deals title="Big moves elsewhere" deals={s.deals} careerId={careerId} color="tangerine" />}
        </div>
      )}
      {s.dugout.length > 0 && <Dugout list={s.dugout} />}
      {s.farewells.length > 0 && <Farewells list={s.farewells} />}
    </section>
  )
}

function Seasons({ seasons, careerId }) {
  const [on, setOn] = useState(seasons[0].year)
  useEffect(() => {
    // The season filling the middle of the screen is the one lit in the bar
    const watch = new IntersectionObserver((entries) => entries.forEach((e) => { if (e.isIntersecting) setOn(Number(e.target.id.slice(7))) }), { rootMargin: '-35% 0px -60% 0px' })
    seasons.forEach((s) => watch.observe(document.getElementById(`season-${s.year}`)))
    return () => watch.disconnect()
  }, [seasons])
  const go = (year) => document.getElementById(`season-${year}`)?.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' })
  return (
    <>
      <div className="sticky top-[5.25rem] z-10 mb-6"><Tabs label="Season" value={on} onChange={go} tabs={seasons.map((s) => ({ id: s.year, label: s.season_label }))} /></div>
      <div className="space-y-14">{seasons.map((s) => <Season key={s.year} season={s} careerId={careerId} />)}</div>
    </>
  )
}

const worthTelling = (s) => s.spells.length || s.champions.length || s.ballon_dor || s.deals.length || s.your_deals.length || s.dugout.length || s.farewells.length

export default function Timeline() {
  const { career } = useOutletContext()
  const [gender, setGender] = useState(0)
  const state = useApi(career ? `/careers/${career.id}/story${qs({ gender })}` : null)
  if (!career) return <EmptyState icon="public" title="No universe selected" />
  return (
    <div>
      <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <h1 className="font-display text-giant font-normal not-italic">Timeline</h1>
        <PillGroup label="Gender" value={gender} onChange={setGender} options={[{ value: 0, label: 'Men' }, { value: 1, label: 'Women' }]} />
      </header>
      <Async state={state} loadingLabel="Rewinding the tapes">
        {(data) => {
          const seasons = data.seasons.filter(worthTelling)
          return seasons.length ? <Seasons key={`${career.id}-${gender}`} seasons={seasons} careerId={career.id} /> : <EmptyState icon="history" title="Nothing here yet">Sync a save and its story starts here.</EmptyState>
        }}
      </Async>
    </div>
  )
}
