// Draws the whole career on one portrait picture to save or share.
import { emblemOf } from './emblems'
import { formatFee } from './format'
import { kitOf } from './kits'
import { clubVars } from './theme'

const W = 1080, H = 1350, EDGE = 64
const NIGHT = '7, 11, 31', CHALK = '#f8f9ff', DIM = '#b9c0e0', FLOOD = '#ffe600'
const DISPLAY = 'Anton, Impact, sans-serif', HEAD = '"Barlow Condensed", "Arial Narrow", sans-serif'

const load = (src) => new Promise((done) => {
  if (!src) return done(null)
  const img = new Image()
  img.onload = () => done(img)
  img.onerror = () => done(null)
  img.src = src
})
const crest = (club) => load(club?.game_id && `/api/images/club/${club.game_id}`)
const face = (player) => load(player?.game_id && `/api/images/player/${player.game_id}`)

/** The club's shirt filling a box: the same designs as kitBackground in lib/kits.js. */
function paintKit(ctx, club, x, y, w, h, unit) {
  const kit = kitOf(club) || { pattern: 'plain', a: '#00813a', b: '#ffe600', c: '#7c4dff' }
  const { pattern, a, b, c } = kit
  const box = (color, left, top, right, bottom) => { ctx.fillStyle = color; ctx.fillRect(x + left * w, y + top * h, (right - left) * w, (bottom - top) * h) }
  // A slanted band: `from` and `to` are where it starts and ends along the middle of the box
  const band = (color, from, to, lean = 0.3) => {
    ctx.fillStyle = color
    ctx.beginPath()
    ctx.moveTo(x + from * w + lean * h, y); ctx.lineTo(x + to * w + lean * h, y)
    ctx.lineTo(x + to * w - lean * h, y + h); ctx.lineTo(x + from * w - lean * h, y + h)
    ctx.fill()
  }
  ctx.save()
  ctx.beginPath(); ctx.rect(x, y, w, h); ctx.clip()
  box(a, 0, 0, 1, 1)
  if (pattern === 'stripes') for (let i = 1; i * unit < w; i += 2) box(b, (i * unit) / w, 0, ((i + 1) * unit) / w, 1)
  else if (pattern === 'hoops') for (let i = 1; i * unit < h; i += 2) box(b, 0, (i * unit) / h, 1, ((i + 1) * unit) / h)
  else if (pattern === 'centre') { box(c, 0.32, 0, 0.68, 1); box(b, 0.34, 0, 0.66, 1) }
  else if (pattern === 'chest') { box(c, 0, 0.34, 1, 0.66); box(b, 0, 0.38, 1, 0.62) }
  else if (pattern === 'sash' || pattern === 'chevron') band(b, 0.42, 0.58)
  else if (pattern === 'halves') box(b, 0.5, 0, 1, 1)
  else if (pattern === 'diagonal') band(b, -1, 0.5)
  else if (pattern === 'quarters') { box(b, 0.5, 0, 1, 0.5); box(b, 0, 0.5, 0.5, 1) }
  else if (pattern === 'checks') { for (let i = 0; i * unit < w; i++) for (let j = i % 2; j * unit < h; j += 2) { ctx.fillStyle = b; ctx.fillRect(x + i * unit, y + j * unit, unit, unit) } }
  else if (pattern === 'sleeves') { box(b, 0, 0, 0.14, 1); box(b, 0.86, 0, 1, 1) }
  else { band(b, 0.7, 0.73); band(c, 0.75, 0.76) }
  ctx.restore()
}

/** The club's figure in white: the drawings are masks, so their brightness becomes the opacity. */
async function emblem(club, size) {
  const art = emblemOf(club)
  const img = await load(art?.src)
  if (!img) return null
  const canvas = Object.assign(document.createElement('canvas'), { width: size, height: size })
  const ctx = canvas.getContext('2d')
  if (art.looks === 'right') { ctx.translate(size, 0); ctx.scale(-1, 1) }
  contain(ctx, img, 0, 0, size, size)
  const pixels = ctx.getImageData(0, 0, size, size)
  for (let i = 0; i < pixels.data.length; i += 4) {
    const [r, g, b, alpha] = pixels.data.slice(i, i + 4)
    pixels.data.set([255, 255, 255, ((0.2126 * r + 0.7152 * g + 0.0722 * b) * alpha) / 255], i)
  }
  ctx.putImageData(pixels, 0, 0)
  return canvas
}

/** Fits an image in a box without stretching it, standing on the bottom if asked. */
function contain(ctx, img, x, y, w, h, bottom = false) {
  if (!img) return
  const iw = img.naturalWidth || img.width || w, ih = img.naturalHeight || img.height || h
  const k = Math.min(w / iw, h / ih)
  ctx.drawImage(img, x + (w - iw * k) / 2, y + (h - ih * k) * (bottom ? 1 : 0.5), iw * k, ih * k)
}

/** One line of text, made smaller until it fits `max`. */
function text(ctx, str, x, y, { size, font = HEAD, weight = 700, color = CHALK, align = 'left', max = W, upper = false }) {
  const line = upper ? String(str).toUpperCase() : String(str)
  ctx.textAlign = align
  ctx.fillStyle = color
  let px = size
  do ctx.font = `${font === DISPLAY ? 400 : weight} ${px}px ${font}`
  while (ctx.measureText(line).width > max && (px -= 2) > 14)
  ctx.fillText(line, x, y, max)
}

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
  await Promise.all([`80px Anton`, `700 40px "Barlow Condensed"`, `800 40px "Barlow Condensed"`].map((f) => document.fonts.load(f).catch(() => null)))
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

  const canvas = Object.assign(document.createElement('canvas'), { width: W, height: H })
  const ctx = canvas.getContext('2d')
  const shade = (x, y, w, h, stops_, sideways) => {
    const g = sideways ? ctx.createLinearGradient(x, 0, x + w, 0) : ctx.createLinearGradient(0, y, 0, y + h)
    stops_.forEach(([at, alpha]) => g.addColorStop(at, `rgba(${NIGHT}, ${alpha})`))
    ctx.fillStyle = g
    ctx.fillRect(x, y, w, h)
  }
  ctx.fillStyle = `rgb(${NIGHT})`
  ctx.fillRect(0, 0, W, H)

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

  text(ctx, 'FC Universe', EDGE, 1314, { size: 34, font: DISPLAY, upper: true })
  text(ctx, [career.name, career.game_version].filter(Boolean).join(', '), W - EDGE, 1312, { size: 30, color: DIM, align: 'right', max: 600 })
  return canvas
}
