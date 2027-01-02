// Draws one season at one club on a portrait picture to save or share. What goes on it depends on
// what the save kept: recent seasons have everybody's numbers, older ones little but deals and cups.
import { CHALK, contain, crest, DIM, DISPLAY, EDGE, emblem, face, FLOOD, load, newCard, NIGHT, paintKit, signature, text, W } from './cardCanvas'
import { formatFee, ordinal, surname } from './format'
import { clubVars } from './theme'

const WIDE = W - 2 * EDGE, BOTTOM = 1262
const PITCH = 'rgb(0, 200, 83)', DERBY = 'rgb(214, 16, 54)', GREY = 'rgb(70, 83, 138)'
const plural = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`

/** "Finished 7th in the England Premier League", or how it stands now. */
export function finish(c) {
  if (!c.position) return c.league
  return c.is_current ? `${ordinal(c.position)} in ${c.league} so far` : c.left_midseason ? `${ordinal(c.position)} in ${c.league} when you left` : `Finished ${ordinal(c.position)} in ${c.league}`
}

/** A long name as two lines of about the same length, a short one as it is. */
function inTwo(name) {
  const words = name.split(' ')
  if (name.length < 13 || words.length < 2) return [name]
  const splits = words.slice(1).map((_, i) => [words.slice(0, i + 1).join(' '), words.slice(i + 1).join(' ')])
  return splits.sort((a, b) => Math.max(...a.map((s) => s.length)) - Math.max(...b.map((s) => s.length)))[0]
}

/** The season's faces: one big one, and up to `rows` more beside them. */
function cast(c, rows) {
  const most = (key, pool = c.squad) => pool.filter((r) => r.player && r[key]).sort((a, b) => b[key] - a[key] || (b.appearances || 0) - (a.appearances || 0))[0]
  const regular = 0.4 * Math.max(0, ...c.squad.map((r) => r.appearances || 0))
  const award = c.awards.find((a) => a.name === 'Club Player of the Season')
  const voted = award && c.squad.find((r) => r.player?.id === award.player?.id)
  const best = voted || most('avg_rating', c.squad.filter((r) => r.appearances >= regular))
  const [goals, assists, sheets] = ['goals', 'assists', 'clean_sheets'].map((k) => most(k))
  const deal = (d, label) => d && { label, value: d.fee ? formatFee(d.fee) : { loan: 'Loan', free: 'Free', youth: 'Academy' }[d.type] || 'Signed', name: d.name, player: d.player }
  const signing = deal(c.signings[0], 'Biggest signing')
  const sale = c.departures[0]?.fee ? deal(c.departures[0], 'Biggest sale') : null
  const list = [
    goals && { label: 'Top scorer', value: goals.goals, name: goals.player.name, player: goals.player },
    assists && { label: 'Most assists', value: assists.assists, name: assists.player.name, player: assists.player },
    c.riser && { label: `Most improved, ${c.riser.from} to ${c.riser.to}`, value: `+${c.riser.to - c.riser.from}`, name: c.riser.player.name, player: c.riser.player },
    signing, sale,
    sheets && { label: 'Most clean sheets', value: sheets.clean_sheets, name: sheets.player.name, player: sheets.player },
  ].filter(Boolean)
  const star = best ? {
    label: voted ? 'Player of the season' : c.is_current ? 'Best rated so far' : 'Best rated', value: best.avg_rating?.toFixed(2), name: best.player.name, player: best.player,
    note: [plural(best.appearances || 0, 'game'), best.goals && plural(best.goals, 'goal'), best.assists && plural(best.assists, 'assist'), best.player.position === 'GK' && best.clean_sheets && plural(best.clean_sheets, 'clean sheet')].filter(Boolean).slice(0, 3).join(', '),
  } : list.shift()
  return { star, rows: list.slice(0, rows) }
}

/** Trophies first, then how far the other cups went. */
function cups(c) {
  const won = c.trophies.map((t) => ({ name: t.name, icon: t.icon }))
  const names = new Set(won.map((t) => t.name))
  return { won: won.slice(0, 4), runs: c.cup_runs.filter((r) => r.state !== 'won' && !names.has(r.name) && r.played).slice(0, 4) }
}

export async function drawSeasonCard({ career, chapter: c }) {
  const { won, runs } = cups(c)
  const hasCups = won.length + runs.length > 0
  const top = hasCups ? 1000 : 760, tall = BOTTOM - top
  const { star, rows } = cast(c, Math.floor((tall + 12) / 90))
  // Room left beside the big face is for the rest of the squad
  const lines = hasCups ? 1 : Math.max(0, 3 - rows.length)
  const others = rows.length < 3 ? c.squad_then.filter((p) => p.id !== star?.player?.id && !rows.some((r) => r.player?.id === p.id)).slice(0, 8 * lines) : []
  const [badge, figure, cupArt, runArt, starFace, rowFaces, otherFaces] = await Promise.all([
    crest(c.club), emblem(c.club, 760), Promise.all(won.map((t) => load(t.icon))), Promise.all(runs.map((r) => load(r.icon))),
    face(star?.player), Promise.all(rows.map((r) => face(r.player))), Promise.all(others.map(face)),
  ])
  const crowd = others.map((p, i) => ({ ...p, photo: otherFaces[i] })).sort((a, b) => !a.photo - !b.photo).slice(0, 4 * lines)
  const { canvas, ctx, shade } = await newCard()
  const light = Number(clubVars(c.club)['--shade'] ?? 0.15)

  // The shirt with the season across it
  paintKit(ctx, c.club, 0, 0, W, 560, 90)
  shade(0, 0, W, 561, [[0, light], [0.35, light + 0.15], [0.7, 0.8], [1, 1]])
  ctx.globalAlpha = 0.38
  if (figure) ctx.drawImage(figure, W - 560, -30, 590, 590)
  ctx.globalAlpha = 1
  shade(0, 200, W, 361, [[0, 0], [0.5, 0.5], [1, 1]])
  contain(ctx, badge, EDGE, 52, 150, 150)
  ctx.shadowColor = `rgba(${NIGHT}, .8)`
  ctx.shadowBlur = 24
  text(ctx, c.club.name, EDGE + 176, 150, { size: 72, font: DISPLAY, max: WIDE - 176, upper: true })
  text(ctx, c.season_label, EDGE - 6, 468, { size: 270, font: DISPLAY, color: FLOOD, max: WIDE })
  ctx.shadowBlur = 0
  text(ctx, c.position === 1 && !c.is_current && !c.left_midseason ? `${c.league} champions` : finish(c), EDGE, 538, { size: 50, weight: 800, max: WIDE })

  // Won, drawn and lost as shares of one bar, cut like the plates in the app
  const results = [['won', c.wins, PITCH, `rgb(${NIGHT})`], ['drawn', c.draws, GREY, CHALK], ['lost', c.losses, DERBY, CHALK]].filter(([, n]) => n > 0)
  const games = results.reduce((sum, [, n]) => sum + n, 0)
  if (games) {
    const least = 148, gap = 8, lean = 11, y = 572, h = 82
    const room = WIDE - gap * (results.length - 1)
    const small = results.filter(([, n]) => (n / games) * room < least)
    const shared = results.filter((r) => !small.includes(r)).reduce((sum, [, n]) => sum + n, 0)
    let x = EDGE
    results.forEach((r, i) => {
      const [label, n, color, ink] = r
      const w = small.includes(r) ? least : (n / shared) * (room - least * small.length)
      const l = i ? lean : 0, e = i < results.length - 1 ? lean : 0
      ctx.fillStyle = color
      ctx.beginPath()
      ctx.moveTo(x + l, y); ctx.lineTo(x + w + e, y); ctx.lineTo(x + w - e, y + h); ctx.lineTo(x - l, y + h)
      ctx.fill()
      text(ctx, n, x + 22, y + 62, { size: 56, font: DISPLAY, color: ink })
      const digits = ctx.measureText(String(n)).width
      text(ctx, label, x + 32 + digits, y + 60, { size: 32, weight: 800, color: ink, max: w - 46 - digits })
      x += w + gap
    })
    const line = [[c.matches, c.matches === 1 ? 'match' : 'matches'], [c.goals_for, 'scored'], [c.goals_against, 'conceded'], [`${Math.round((c.wins / games) * 100)}%`, 'won']]
    line.forEach(([value, label], i) => {
      const at = EDGE + (i * WIDE) / 4
      text(ctx, value, at, 722, { size: 56, font: DISPLAY })
      const digits = ctx.measureText(String(value)).width
      text(ctx, label, at + digits + 12, 720, { size: 32, color: DIM, max: WIDE / 4 - digits - 20 })
    })
  } else text(ctx, 'The season is about to start', EDGE, 660, { size: 60, font: DISPLAY, color: DIM, upper: true })

  if (hasCups) {
    const y = 764, h = 206
    const share = !runs.length ? WIDE : won.length ? Math.min(WIDE * (won.length > 3 ? 0.68 : 0.62), won.length * 220) : 0
    won.forEach((t, i) => {
      const w = share / won.length, x = EDGE + i * w
      if (won.length === 1 && !runs.length) { // alone: the cup beside its name
        contain(ctx, cupArt[i], x, y, 210, h)
        text(ctx, 'Winners', x + 244, y + 84, { size: 44, weight: 800, color: FLOOD })
        text(ctx, t.name, x + 244, y + 154, { size: 74, font: DISPLAY, max: w - 244, upper: true })
      } else {
        contain(ctx, cupArt[i], x + 8, y, w - 16, h - 66, true)
        inTwo(t.name).forEach((part, k) => text(ctx, part, x + w / 2, y + h - 34 + k * 27, { size: 25, weight: 800, align: 'center', max: w - 10, upper: true }))
      }
    })
    const x = EDGE + share + (share ? 32 : 0), step = h / Math.max(runs.length, 3), up = runs.length < 3 ? (h - step * runs.length) / 2 : 0
    runs.forEach((r, i) => {
      const at = y + up + i * step
      contain(ctx, runArt[i], x, at + 4, 52, step - 8)
      const wide = W - EDGE - x - 70
      if (share) {
        text(ctx, r.name, x + 70, at + step / 2 - 2, { size: 28, weight: 800, max: wide, upper: true })
        text(ctx, r.verdict, x + 70, at + step / 2 + 24, { size: 26, color: DIM, max: wide })
      } else {
        text(ctx, r.name, x + 70, at + step / 2 + 12, { size: 36, weight: 800, max: wide * 0.55, upper: true })
        text(ctx, r.verdict, W - EDGE, at + step / 2 + 12, { size: 34, color: DIM, align: 'right', max: wide * 0.42 })
      }
    })
  }

  // The face of the season on the club's shirt
  const beside = rows.length + crowd.length > 0
  const big = beside ? 430 : WIDE
  if (star) {
    ctx.save()
    ctx.beginPath(); ctx.roundRect(EDGE, top, big, tall, 18); ctx.clip()
    paintKit(ctx, c.club, EDGE, top, big, tall, 44)
    shade(EDGE, top, big, tall, [[0, 0.9], [0.5, 0.6], [1, light]], true)
    const size = Math.min(tall * 0.94, 400)
    if (starFace) contain(ctx, starFace, EDGE + big - size * (tall > 300 ? 0.98 : 0.86), top + tall - size, size, size, true)
    else {
      ctx.globalAlpha = 0.45
      contain(ctx, badge, EDGE + big - size * 0.8, top + tall * (tall > 300 ? 0.28 : 0.12), size * 0.72, size * 0.72)
      ctx.globalAlpha = 1
    }
    shade(EDGE, top + tall * 0.45, big, tall * 0.55 + 1, [[0, 0], [0.55, 0.72], [1, 0.95]])
    ctx.restore()
    text(ctx, star.label, EDGE + 22, top + 42, { size: 30, weight: 800, max: big - 44 })
    text(ctx, star.value, EDGE + 22, top + 110, { size: 70, font: DISPLAY, color: FLOOD, max: big * 0.55 })
    const low = top + tall - (star.note ? 58 : 24)
    text(ctx, star.name, EDGE + 22, low, { size: tall > 300 ? 60 : 50, font: DISPLAY, max: big - 44, upper: true })
    if (star.note) text(ctx, star.note, EDGE + 22, top + tall - 20, { size: 29, max: big - 44 })
  }

  const x = EDGE + big + 16, w = W - EDGE - x, gap = 12
  const each = !rows.length ? 0 : crowd.length ? (hasCups ? 78 : 112) : Math.min((tall - gap * (rows.length - 1)) / rows.length, 150)
  const strip = tall - rows.length * (each + gap) // what the rows leave
  rows.forEach((r, i) => {
    const y = top + i * (each + gap), middle = y + each / 2
    ctx.save()
    ctx.beginPath(); ctx.roundRect(x, y, w, each, 14); ctx.clip()
    ctx.fillStyle = 'rgb(18, 26, 62)'
    ctx.fillRect(x, y, w, each)
    contain(ctx, rowFaces[i] || badge, x + 10, y + 6, 104, each - (rowFaces[i] ? 6 : 12), !!rowFaces[i])
    ctx.restore()
    ctx.font = `400 46px ${DISPLAY}`
    const number = Math.min(ctx.measureText(r.value).width, 210)
    text(ctx, r.label, x + 126, middle - 8, { size: 26, color: DIM, max: w - 166 - number })
    text(ctx, r.name, x + 126, middle + 26, { size: 36, weight: 800, max: w - 166 - number, upper: true })
    text(ctx, r.value, x + w - 20, middle + 17, { size: 46, font: DISPLAY, color: FLOOD, align: 'right', max: 210 })
  })
  if (crowd.length) {
    const across = Math.min(4, crowd.length), one = w / across, high = (strip - 38) / Math.ceil(crowd.length / 4)
    text(ctx, 'Also in the squad', x + 4, BOTTOM - strip + 28, { size: 28, color: DIM })
    crowd.forEach((p, i) => {
      const at = x + (i % across) * one, y = BOTTOM - strip + 38 + Math.floor(i / across) * high
      contain(ctx, p.photo || badge, at, y + 6, one - 8, high - 42, true)
      text(ctx, surname(p.name), at + (one - 8) / 2, y + high - 8, { size: 27, weight: 800, align: 'center', max: one - 10, upper: true })
    })
  }

  // Games and goals can add up to more than the matches above when the user joined or left halfway
  signature(ctx, career)
  if (c.squad.length && (c.joined_midseason || c.left_midseason)) text(ctx, 'Player numbers cover the whole season', W / 2 + 10, 1312, { size: 26, color: DIM, align: 'center', max: 400 })
  return canvas
}
