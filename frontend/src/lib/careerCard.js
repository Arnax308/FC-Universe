// Draws the whole career on one portrait picture to save or share.
import { CHALK, contain, crest, DIM, DISPLAY, EDGE, emblem, face, FLOOD, load, newCard, NIGHT, paintKit, signature, text, W } from './cardCanvas'
import { formatFee } from './format'
import { clubVars } from './theme'

/** Consecutive seasons at one club as a single stop. */
function stops(chapters) {
  const out = []
  for (const c of [...chapters].reverse()) {
    const last = out[out.length - 1]
    if (last?.club.id === c.club.id) last.to = c.season_label
    else out.push({ club: c.club, from: c.season_label, to: c.season_label })
  }
  return out
}

export async function drawCareerCard({ career, profile, chapters, legends, signing }) {
  const journey = stops(chapters)
  const shown = journey.slice(-6)
  const cabinet = []
  for (const t of chapters.flatMap((c) => c.trophies)) {
    const same = cabinet.find((x) => x.name === t.name)
    if (same) same.count++
    else cabinet.push({ name: t.name, icon: t.icon, count: 1 })
  }
  cabinet.sort((a, b) => b.count - a.count)
  const cups = cabinet.slice(0, 6)
  const people = [
    legends.goals && { label: 'Top scorer', value: `${legends.goals.value} goals`, name: legends.goals.player.name, player: legends.goals.player, club: legends.goals.club },
    legends.assists && { label: 'Most assists', value: `${legends.assists.value} assists`, name: legends.assists.player.name, player: legends.assists.player, club: legends.assists.club },
    signing && { label: 'Record signing', value: formatFee(signing.fee), name: signing.name, player: signing.player, club: signing.to_club },
  ].filter(Boolean)
  const club = career.team || journey[journey.length - 1]?.club
  const [badge, figure, crests, cupArt, faces] = await Promise.all([
    crest(club), emblem(club, 760), Promise.all(shown.map((s) => crest(s.club))),
    Promise.all(cups.map((t) => load(t.icon))), Promise.all(people.map(async (p) => await face(p.player) || crest(p.club))),
  ])

  const { canvas, ctx, shade } = await newCard()

  // The shirt, its figure, and night rising from the bottom so the text reads on any colour
  const light = Number(clubVars(club)['--shade'] ?? 0.15)
  paintKit(ctx, club, 0, 0, W, 640, 90)
  shade(0, 0, W, 641, [[0, light], [0.3, light + 0.2], [0.62, 0.8], [1, 1]])
  ctx.globalAlpha = 0.38
  if (figure) ctx.drawImage(figure, W - 640, -40, 680, 680)
  ctx.globalAlpha = 1
  shade(0, 250, W, 391, [[0, 0], [0.5, 0.55], [1, 1]])
  contain(ctx, badge, EDGE, 56, 180, 180)

  ctx.shadowColor = `rgba(${NIGHT}, .8)`
  ctx.shadowBlur = 24
  text(ctx, profile.manager_name || career.manager_name || 'The manager', EDGE, 408, { size: 150, font: DISPLAY, max: W - 2 * EDGE, upper: true })
  ctx.shadowBlur = 0
  const first = chapters[chapters.length - 1].season_label, last = chapters[0].season_label
  text(ctx, first === last ? first : `${first} to ${last}`, EDGE, 466, { size: 46, weight: 800, color: CHALK })

  const numbers = [[profile.total_trophies, 'trophies', FLOOD], [profile.career_matches, 'matches', CHALK], [profile.career_wins, 'wins', CHALK], [`${Math.round(profile.career_win_pct)}%`, 'win rate', CHALK]]
  numbers.forEach(([value, label, color], i) => {
    const x = EDGE + i * ((W - 2 * EDGE) / 4)
    text(ctx, value, x, 598, { size: 104, font: DISPLAY, color, max: 220 })
    text(ctx, label, x, 638, { size: 34, color: DIM })
  })

  // Trophies, each with how often it was won
  if (cups.length) {
    const wide = (W - 2 * EDGE) / Math.max(cups.length, 4)
    cups.forEach((t, i) => {
      const x = EDGE + i * wide
      contain(ctx, cupArt[i], x + 8, 676, wide - 16, 150, true)
      if (t.count > 1) {
        ctx.fillStyle = FLOOD
        ctx.beginPath(); ctx.roundRect(x + wide - 62, 680, 54, 44, 8); ctx.fill()
        text(ctx, `${t.count}×`, x + wide - 35, 714, { size: 32, font: DISPLAY, color: `rgb(${NIGHT})`, align: 'center' })
      }
      text(ctx, t.name, x + wide / 2, 864, { size: 28, weight: 800, align: 'center', max: wide - 12, upper: true })
    })
  } else text(ctx, 'Still hunting the first trophy', EDGE, 780, { size: 54, font: DISPLAY, color: DIM, upper: true })

  // The clubs, one shirt after the other
  const top = 900, tall = 170, gap = 10, lean = 26
  const wide = (W - 2 * EDGE - gap * (shown.length - 1)) / shown.length
  shown.forEach((s, i) => {
    const x = EDGE + i * (wide + gap)
    const l = i ? lean / 2 : 0, r = i < shown.length - 1 ? lean / 2 : 0
    ctx.save()
    ctx.beginPath()
    ctx.moveTo(x + l, top); ctx.lineTo(x + wide + r, top); ctx.lineTo(x + wide - r, top + tall); ctx.lineTo(x - l, top + tall)
    ctx.closePath(); ctx.clip()
    paintKit(ctx, s.club, x - lean, top, wide + 2 * lean, tall, 34)
    shade(x - lean, top, wide + 2 * lean, tall, [[0, 0.35], [0.5, 0.6], [1, 0.95]])
    ctx.restore()
    const years = s.from === s.to ? s.from : `${s.from} to ${s.to}`
    if (shown.length > 3) {
      contain(ctx, crests[i], x + wide / 2 - 42, top + 12, 84, 84)
      text(ctx, s.club.name, x + wide / 2, top + 128, { size: 30, weight: 800, align: 'center', max: wide - 24, upper: true })
      text(ctx, years, x + wide / 2, top + 156, { size: 24, color: DIM, align: 'center', max: wide - 24 })
    } else {
      contain(ctx, crests[i], x + 26, top + 30, 110, 110)
      text(ctx, s.club.name, x + 156, top + 88, { size: 46, font: DISPLAY, max: wide - 184, upper: true })
      text(ctx, years, x + 156, top + 130, { size: 32, max: wide - 184 })
    }
  })

  // The people who made it
  people.forEach((p, i) => {
    const w = (W - 2 * EDGE - 16 * (people.length - 1)) / people.length, x = EDGE + i * (w + 16)
    ctx.save()
    ctx.beginPath(); ctx.roundRect(x, 1090, w, 170, 14); ctx.clip()
    paintKit(ctx, p.club, x, 1090, w, 170, 24)
    shade(x, 1090, w, 170, [[0, 0.96], [0.5, 0.88], [1, 0.3]], true)
    contain(ctx, faces[i], x + w - 156, 1104, 160, 156, true)
    ctx.restore()
    text(ctx, p.label, x + 18, 1128, { size: 26, color: DIM })
    text(ctx, p.value, x + 18, 1186, { size: 50, font: DISPLAY, color: FLOOD, max: w - 150 })
    text(ctx, p.name, x + 18, 1236, { size: 34, weight: 800, max: w - 130, upper: true })
  })

  signature(ctx, career)
  return canvas
}
