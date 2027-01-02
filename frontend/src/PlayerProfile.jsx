import { useState } from 'react'
import { Link, useNavigate, useOutletContext, useParams } from 'react-router-dom'
import { useApi } from './lib/api'
import { formatFee, playerName, seasonLabel, statColor } from './lib/format'
import { FutCard, LowerThird, PitchLines, ThemeScope } from './components/broadcast'
import { GrowthChart } from './components/growth'
import { ClubCrest, TrophyImage } from './components/media'
import { HonourChip, RoleChip, StarButton } from './components/players'
import RenameTrophy from './components/RenameTrophy'
import { Async, EmptyState, Flag, Icon, PositionChip, SectionBanner, StatBar } from './components/ui'

const GROUPS = [
  { title: 'Pace', color: 'cyan', keys: [['acceleration', 'Acceleration'], ['sprint_speed', 'Sprint speed']] },
  { title: 'Shooting', color: 'derby', keys: [['positioning', 'Positioning'], ['finishing', 'Finishing'], ['shot_power', 'Shot power'], ['long_shots', 'Long shots'], ['volleys', 'Volleys'], ['penalties', 'Penalties']] },
  { title: 'Passing', color: 'pitch', keys: [['vision', 'Vision'], ['crossing', 'Crossing'], ['free_kick_accuracy', 'FK accuracy'], ['short_passing', 'Short passing'], ['long_passing', 'Long passing'], ['curve', 'Curve']] },
  { title: 'Dribbling', color: 'flood', keys: [['agility', 'Agility'], ['balance', 'Balance'], ['reactions', 'Reactions'], ['ball_control', 'Ball control'], ['dribbling', 'Dribbling'], ['composure', 'Composure']] },
  { title: 'Defending', color: 'violet', keys: [['interceptions', 'Interceptions'], ['heading_accuracy', 'Heading'], ['defensive_awareness', 'Def. awareness'], ['standing_tackle', 'Stand tackle'], ['sliding_tackle', 'Slide tackle']] },
  { title: 'Physical', color: 'tangerine', keys: [['jumping', 'Jumping'], ['stamina', 'Stamina'], ['strength', 'Strength'], ['aggression', 'Aggression']] },
]
const GK_GROUP = { title: 'Goalkeeping', color: 'flood', keys: [['gk_diving', 'Diving'], ['gk_handling', 'Handling'], ['gk_kicking', 'Kicking'], ['gk_positioning', 'Positioning'], ['gk_reflexes', 'Reflexes']] }

const avg = (p, keys) => {
  const vals = keys.map(([k]) => p[k]).filter((v) => v !== null && v !== undefined)
  return vals.length ? Math.round(vals.reduce((a, b) => a + b, 0) / vals.length) : 0
}

function Radar({ player }) {
  const axes = GROUPS.map((g) => ({ label: g.title.slice(0, 3).toUpperCase(), value: avg(player, g.keys) }))
  const cx = 110, cy = 110, r = 84
  const pt = (i, v) => {
    const a = (Math.PI * 2 * i) / axes.length - Math.PI / 2
    return [cx + Math.cos(a) * r * (v / 99), cy + Math.sin(a) * r * (v / 99)]
  }
  const poly = axes.map((a, i) => pt(i, a.value).join(',')).join(' ')
  return (
    <svg viewBox="0 -20 220 260" className="mx-auto w-full max-w-xs" role="img" aria-label={axes.map((a) => `${a.label} ${a.value}`).join(', ')}>
      {[33, 66, 99].map((ring) => (
        <polygon key={ring} points={axes.map((_, i) => pt(i, ring).join(',')).join(' ')} fill="none" stroke="rgb(255 255 255 / .12)" />
      ))}
      {axes.map((_, i) => <line key={i} x1={cx} y1={cy} x2={pt(i, 99)[0]} y2={pt(i, 99)[1]} stroke="rgb(255 255 255 / .1)" />)}
      <polygon points={poly} fill="rgb(var(--club-1) / .45)" stroke="rgb(var(--club-1))" strokeWidth="3" strokeLinejoin="round" />
      {axes.map((a, i) => {
        const [x, y] = pt(i, 122)
        return (
          <g key={a.label}>
            <text x={x} y={y - 4} textAnchor="middle" fontFamily="Barlow Condensed" fontWeight="800" fontSize="12" fill="rgb(var(--chalk-dim))">{a.label}</text>
            <text x={x} y={y + 11} textAnchor="middle" fontFamily="Anton" fontSize="15" fill={statColor(a.value)}>{a.value}</text>
          </g>
        )
      })}
    </svg>
  )
}

function Stars({ value, label }) {
  return (
    <div className="flex items-center justify-between gap-2">
      <span className="label">{label}</span>
      <span className="flex" aria-label={`${value ?? 0} of 5`}>
        {[1, 2, 3, 4, 5].map((i) => <Icon key={i} name="star" fill={i <= (value || 0)} className={`text-xl ${i <= (value || 0) ? 'text-flood' : 'text-white/20'}`} />)}
      </span>
    </div>
  )
}

const n = (v) => (v === null || v === undefined ? '—' : v)

function SeasonStats({ stats, totals, isGk }) {
  const [open, setOpen] = useState(null)
  const cols = [
    ['appearances', 'Apps', ''],
    ['goals', 'G', 'text-pitch'],
    ['assists', 'A', 'text-cyan'],
    ...(isGk ? [['clean_sheets', 'CS', 'text-violet']] : []),
  ]
  const tracked = stats.filter((s) => s.appearances !== null || s.competitions.length)
  return (
    <section className="panel overflow-hidden">
      <div className="p-5 pb-0">
        <SectionBanner title="Season by season" color="pitch" />
        <div className="mb-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
          {[['Apps', totals?.appearances, 'text-chalk'], ['Goals', totals?.goals, 'text-pitch'], ['Assists', totals?.assists, 'text-cyan'],
            isGk ? ['Clean sheets', totals?.clean_sheets, 'text-violet'] : ['G + A', (totals?.goals || 0) + (totals?.assists || 0), 'text-flood']].map(([k, v, c]) => (
            <div key={k} className="rounded-lg bg-black/40 px-3 py-2">
              <div className="label">Career {k}</div>
              <div className={`num text-3xl ${c}`}>{v ?? 0}</div>
            </div>
          ))}
        </div>
      </div>
      {stats.length ? (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[34rem] text-left">
            <thead className="bg-black/40 font-head text-sm uppercase text-chalk-dim">
              <tr>
                <th scope="col" className="px-5 py-2">Season</th>
                <th scope="col" className="px-3 py-2">Club</th>
                {cols.map(([k, label]) => <th key={k} scope="col" className="px-3 py-2 text-right">{label}</th>)}
                <th scope="col" className="px-3 py-2 text-right" title="Yellow / red cards">Cards</th>
                <th scope="col" className="px-5 py-2 text-right">Rating</th>
              </tr>
            </thead>
            <tbody>
              {stats.map((s) => {
                const expanded = open === s.season_year
                const canOpen = s.competitions.length > 0
                const moved = new Set(s.competitions.map((c) => c.club?.id)).size > 1 // played for two clubs that season
                return (
                  <FragmentRows key={`${s.season_year}-${s.club_name}`}>
                    <tr className={`border-t border-white/5 ${canOpen ? 'cursor-pointer hover:bg-white/5' : ''}`} onClick={() => canOpen && setOpen(expanded ? null : s.season_year)}>
                      <td className="px-5 py-3">
                        <span className="flex items-center gap-1">
                          {canOpen && <Icon name={expanded ? 'expand_less' : 'expand_more'} className="text-lg text-chalk-dim" />}
                          <span className="num text-lg">{seasonLabel(s.season_year)}</span>
                          {s.so_far && canOpen && <span className="ml-1 text-sm text-chalk-dim">so far</span>}
                        </span>
                      </td>
                      <td className="px-3 py-3">
                        <span className="flex items-center gap-2">
                          <ClubCrest club={s.club} className="h-6 w-6" />{s.club_name}
                          {s.national_team && <span className="chip bg-black/50 text-xs" title="Called up">{s.national_team.name}</span>}
                        </span>
                      </td>
                      {cols.map(([k, , c]) => <td key={k} className={`num px-3 py-3 text-right text-2xl ${c}`}>{n(s[k])}</td>)}
                      <td className="px-3 py-3 text-right text-sm">
                        <span className="inline-block h-3.5 w-2.5 rounded-sm bg-flood align-middle" aria-hidden="true" /> {n(s.yellow_cards)}
                        <span className="ml-2 inline-block h-3.5 w-2.5 rounded-sm bg-derby align-middle" aria-hidden="true" /> {n(s.red_cards)}
                      </td>
                      <td className="num px-5 py-3 text-right text-xl" style={{ color: s.avg_rating ? statColor(s.avg_rating * 10) : undefined }}>{s.avg_rating ? s.avg_rating.toFixed(2) : '—'}</td>
                    </tr>
                    {expanded && s.competitions.map((c) => (
                      <tr key={c.name} className="bg-black/30 text-sm">
                        <td className="px-5 py-2" />
                        <td className="px-3 py-2 text-chalk-dim">
                          <span className="flex items-center gap-2">{moved && <ClubCrest club={c.club} className="h-5 w-5" />}{c.name}</span>
                        </td>
                        {cols.map(([k]) => <td key={k} className="num px-3 py-2 text-right text-lg">{n(c[k])}</td>)}
                        <td className="px-3 py-2 text-right text-chalk-dim">{n(c.yellow_cards)} / {n(c.red_cards)}</td>
                        <td className="num px-5 py-2 text-right">{c.avg_rating ? c.avg_rating.toFixed(2) : '—'}</td>
                      </tr>
                    ))}
                  </FragmentRows>
                )
              })}
            </tbody>
          </table>
          {!tracked.length && <p className="px-5 py-4 text-chalk-dim">No numbers yet — they arrive when you sync a save in which they have played.</p>}
        </div>
      ) : <p className="p-5 text-chalk-dim">No stats recorded yet.</p>}
    </section>
  )
}

function FragmentRows({ children }) {
  return <>{children}</>
}

/** One shelf per club and national team, plus the player's own awards. */
function TrophyCabinets({ cabinets, careerId, onRenamed }) {
  const total = cabinets.reduce((sum, c) => sum + c.total, 0)
  const real = cabinets.some((c) => c.trophies.some((t) => t.seasons.some((s) => s.real)))
  return (
    <section className="panel p-5">
      <SectionBanner title="Trophy cabinets" kicker={total ? `${total} honours` : null} color="flood" />
      {cabinets.length ? (
        <div className="space-y-4">
          {cabinets.map((c) => (
            <section key={`${c.kind}-${c.name}`} className="rounded-xl bg-black/30 p-4">
              <h3 className="mb-3 flex items-center gap-3 text-xl">
                {c.kind === 'individual' ? <Icon name="military_tech" fill className="text-3xl text-cyan" /> : <ClubCrest club={c.club} name={c.name} className="h-9 w-9" />}
                {c.club ? <Link to={`/clubs/${c.club.id}`} className="hover:underline">{c.name}</Link> : c.name}
                <span className="num ml-auto text-2xl text-flood">{c.total}</span>
              </h3>
              <ul className="grid gap-x-6 gap-y-3 sm:grid-cols-2">
                {c.trophies.map((t) => (
                  <li key={t.name} className="flex gap-3">
                    <TrophyImage src={t.icon} name="" className="h-10 w-10 shrink-0 !text-3xl" />
                    <div className="min-w-0">
                      <div className="font-head text-lg font-bold leading-tight">{t.count > 1 && <span className="text-flood">{t.count}× </span>}{t.name}</div>
                      <div className="mt-1 flex flex-wrap gap-1">
                        {t.seasons.map((s, i) => (
                          <span key={i} title={s.real ? 'Real life' : 'This career'} className={`rounded px-1.5 text-sm tabular-nums ${s.real ? 'text-chalk-dim ring-1 ring-inset ring-white/20' : 'bg-flood font-semibold text-night'}`}>{s.label}</span>
                        ))}
                      </div>
                      <RenameTrophy careerId={careerId} trophy={t} onRenamed={onRenamed} />
                    </div>
                  </li>
                ))}
              </ul>
            </section>
          ))}
          {real && <p className="text-sm text-chalk-dim">Yellow seasons were won in this career. Outlined ones were won in real life before it began (source: Wikipedia, CC BY-SA 4.0; smaller cups can be missing).</p>}
        </div>
      ) : <p className="text-chalk-dim">No silverware yet.</p>}
    </section>
  )
}

const MOVE_LABEL = { loan: 'Loan', free: 'Free transfer', release: 'Released', first: 'First club' }

function TransferHistory({ transfers }) {
  return (
    <section className="panel p-5">
      <SectionBanner title="Transfer history" kicker={transfers.length ? 'Newest first' : null} color="tangerine" />
      {transfers.length ? (
        <ol className="space-y-2">
          {transfers.map((t, i) => (
            <li key={i} className="grid grid-cols-[4.5rem_minmax(0,1fr)_auto] items-center gap-3 rounded-lg bg-white/5 px-3 py-2">
              <span className="num text-lg" title={t.date || undefined}>{t.date ? new Date(`${t.date}T00:00`).toLocaleDateString(undefined, { month: 'short', year: 'numeric' }) : t.year || 'Now'}</span>
              <span className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1">
                {t.from_club_name && (
                  <span className="flex items-center gap-2 text-chalk-dim">
                    <ClubCrest club={t.from_club} name={t.from_club_name} className="h-6 w-6 shrink-0" />{t.from_club_name}
                    <Icon name="arrow_forward" className="text-lg text-tangerine" />
                  </span>
                )}
                <span className="flex items-center gap-2 font-semibold">
                  <ClubCrest club={t.to_club} name={t.to_club_name} className="h-6 w-6 shrink-0" />{t.to_club_name}
                </span>
              </span>
              <span className="text-right">
                <span className="block font-head font-bold text-flood">{t.fee ? formatFee(t.fee) : MOVE_LABEL[t.type] || ''}</span>
                {t.real && <span className="label">Real life</span>}
              </span>
            </li>
          ))}
        </ol>
      ) : <p className="text-chalk-dim">No moves known for this player.</p>}
    </section>
  )
}

function Profile({ data, careerId, onChanged }) {
  const navigate = useNavigate()
  const { player, stats, transfers, cabinets, highlights, roles, timeline, conversion_plans: plans } = data
  const isGk = player.position === 'GK'
  const groups = isGk ? [GK_GROUP, ...GROUPS.slice(5)] : GROUPS
  const potentialGap = (player.potential || 0) - (player.overall || 0)

  return (
    <ThemeScope club={player.club}>
      {/* Back to wherever the player was found, scouting filters included */}
      <button type="button" onClick={() => (window.history.state?.idx > 0 ? navigate(-1) : navigate('/players'))} className="mb-4 inline-flex items-center gap-1 font-head font-bold uppercase text-chalk-dim hover:text-chalk">
        <Icon name="arrow_back" /> Back
      </button>

      {/* Hero */}
      <section className="relative mb-8 overflow-hidden rounded-3xl border-2 border-club-1 bg-night-800">
        <div className="stripes absolute inset-0 opacity-30" aria-hidden="true" />
        <div className="absolute inset-0 bg-gradient-to-r from-night-800 via-night-800/85 to-transparent" aria-hidden="true" />
        <PitchLines />
        <div className="relative grid gap-6 p-5 md:grid-cols-[auto_1fr] md:items-end md:p-8">
          <div className="mx-auto md:mx-0"><FutCard player={player} size="lg" /></div>
          <div className="min-w-0">
            <div className="mb-3 flex flex-wrap items-center gap-2">
              <PositionChip pos={player.position} />
              {player.secondary_positions?.split(', ').map((p) => <PositionChip key={p} pos={p} className="opacity-70" />)}
              {player.nationality && <span className="chip bg-black/60"><Flag code={player.nation_code} className="h-3 w-4" /> {player.nationality}</span>}
              {data.national_team && <span className="chip bg-pink text-night"><Icon name="flag" className="text-base" /> {data.national_team.name} squad</span>}
              {player.is_retired && <span className="chip bg-derby">Retired</span>}
            </div>
            {highlights.length > 0 && <div className="mb-3 flex flex-wrap gap-1.5">{highlights.map((h) => <HonourChip key={h.title} honour={h} />)}</div>}
            <LowerThird title={playerName(player)} subtitle={player.club?.name || 'Free agent'} />
            <dl className="mt-5 grid grid-cols-3 gap-2 xl:grid-cols-6">
              {[
                ['Age', player.age ?? '—'],
                ['Height', player.height_cm ? `${player.height_cm}cm` : '—'],
                ['Weight', player.weight_kg ? `${player.weight_kg}kg` : '—'],
                ['Foot', player.foot || '—'],
                ['Shirt', player.jersey_number ? `#${player.jersey_number}` : '—'],
                ['Potential', player.potential ? `${player.potential}${potentialGap > 0 ? ` (+${potentialGap})` : ''}` : '—'],
              ].map(([k, v]) => (
                <div key={k} className="rounded-lg bg-black/50 px-3 py-2">
                  <dt className="label">{k}</dt>
                  <dd className="num text-xl">{v}</dd>
                </div>
              ))}
            </dl>
            <div className="mt-4 flex flex-wrap gap-2">
            <StarButton key={player.id} careerId={careerId} player={player} starred={data.shortlisted} withLabel className="bg-black/50 px-3" />
            {player.club && (
              <Link to={`/clubs/${player.club.id}`} className="inline-flex items-center gap-2 rounded-lg bg-black/50 px-3 py-2 hover:bg-black/70">
                <ClubCrest club={player.club} className="h-7 w-7" />
                <span className="font-head font-bold uppercase">{player.club.name}</span>
                <Icon name="arrow_forward" className="text-chalk-dim" />
              </Link>
            )}
            </div>
          </div>
        </div>
      </section>

      <div className="grid grid-cols-[minmax(0,1fr)] gap-6 xl:grid-cols-[22rem_minmax(0,1fr)]">
        <div className="space-y-6">
          <section className="panel p-5">
            <SectionBanner title="Shape" color="club" />
            <Radar player={player} />
            <div className="mt-4 space-y-2">
              <Stars label="Weak foot" value={player.weak_foot_ability} />
              <Stars label="Skill moves" value={player.skill_moves} />
              <Stars label="Int. reputation" value={player.international_rep} />
            </div>
          </section>

          {roles.length > 0 && (
            <section className="panel p-5">
              <SectionBanner title="Best roles" color="pitch" />
              <div className="flex flex-wrap gap-2">{roles.map((r) => <RoleChip key={r.id} role={r} />)}</div>
            </section>
          )}

          {plans?.length > 0 && (
            <section className="panel p-5">
              <SectionBanner title="Retrain" kicker="Position switch" color="cyan" />
              <ul className="space-y-2">
                {plans.slice(0, 6).map((p) => (
                  <li key={p.target_position} className="flex items-center gap-3 rounded-lg bg-white/5 px-3 py-2">
                    <PositionChip pos={p.target_position} />
                    <span className="flex-1 text-sm text-chalk-dim">{p.difficulty}{p.is_secondary ? ' · already listed' : ''}</span>
                    <span className="num text-lg">{p.weeks}<span className="ml-0.5 font-head text-sm text-chalk-dim">wk</span></span>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>

        <div className="space-y-6">
          <section className="panel p-5">
            <SectionBanner title="Attributes" color="flood" />
            <div className="grid gap-6 sm:grid-cols-2 xl:grid-cols-3">
              {groups.map((g, gi) => (
                <div key={g.title}>
                  <div className="mb-2 flex items-baseline justify-between border-b-2 pb-1" style={{ borderColor: `rgb(var(--${g.color}))` }}>
                    <h3 className="text-xl" style={{ color: `rgb(var(--${g.color}))` }}>{g.title}</h3>
                    <span className="num text-2xl" style={{ color: statColor(avg(player, g.keys)) }}>{avg(player, g.keys)}</span>
                  </div>
                  <div className="space-y-2">
                    {g.keys.map(([k, label], i) => <StatBar key={k} label={label} value={player[k]} delay={gi * 60 + i * 30} />)}
                  </div>
                </div>
              ))}
            </div>
          </section>

          <GrowthChart points={data.growth} potential={player.potential} />

          <SeasonStats stats={stats} totals={data.career_totals} isGk={isGk} />

          <TrophyCabinets cabinets={cabinets} careerId={careerId} onRenamed={onChanged} />
          <TransferHistory transfers={transfers} />

          {timeline.length > 0 && (
            <section className="panel p-5">
              <SectionBanner title="Storylines" color="violet" />
              <ol className="space-y-2">
                {timeline.map((e, i) => (
                  <li key={i} className="flex gap-3 rounded-lg bg-white/5 p-3">
                    <span className="num text-flood">{seasonLabel(e.season_year)}</span>
                    <span>{e.description}</span>
                  </li>
                ))}
              </ol>
            </section>
          )}
        </div>
      </div>
    </ThemeScope>
  )
}

export default function PlayerProfile() {
  const { career } = useOutletContext()
  const { id } = useParams()
  const [version, setVersion] = useState(0) // bumped to read the profile again after a rename
  const state = useApi(career ? `/careers/${career.id}/players/${id}/profile?v=${version}` : null)
  if (!career) return <EmptyState icon="public" title="No universe selected" />
  return <Async state={state} loadingLabel="Pulling up the player">{(data) => <Profile data={data} careerId={career.id} onChanged={() => setVersion((v) => v + 1)} />}</Async>
}
