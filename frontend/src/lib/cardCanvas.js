// What the pictures to save and share are drawn with.
import { emblemOf } from './emblems'
import { facePicture } from './format'
import { kitOf } from './kits'

export const W = 1080, H = 1350, EDGE = 64
export const NIGHT = '7, 11, 31', CHALK = '#f8f9ff', DIM = '#b9c0e0', FLOOD = '#ffe600'
export const DISPLAY = 'Anton, Impact, sans-serif', HEAD = '"Barlow Condensed", "Arial Narrow", sans-serif'

export const load = (src) => new Promise((done) => {
  if (!src) return done(null)
  const img = new Image()
  img.onload = () => done(img)
  img.onerror = () => done(null)
  img.src = src
})
export const crest = (club) => load(club?.game_id && `/api/images/club/${club.game_id}`)
export const face = (player) => load(player?.game_id && facePicture(player.game_id))

/** The club's shirt filling a box: the same designs as kitBackground in lib/kits.js. */
export function paintKit(ctx, club, x, y, w, h, unit) {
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
export async function emblem(club, size) {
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
export function contain(ctx, img, x, y, w, h, bottom = false) {
  if (!img) return
  const iw = img.naturalWidth || img.width || w, ih = img.naturalHeight || img.height || h
  const k = Math.min(w / iw, h / ih)
  ctx.drawImage(img, x + (w - iw * k) / 2, y + (h - ih * k) * (bottom ? 1 : 0.5), iw * k, ih * k)
}

/** One line of text, made smaller until it fits `max`. */
export function text(ctx, str, x, y, { size, font = HEAD, weight = 700, color = CHALK, align = 'left', max = W, upper = false }) {
  const line = upper ? String(str).toUpperCase() : String(str)
  ctx.textAlign = align
  ctx.fillStyle = color
  let px = size
  do ctx.font = `${font === DISPLAY ? 400 : weight} ${px}px ${font}`
  while (ctx.measureText(line).width > max && (px -= 2) > 14)
  ctx.fillText(line, x, y, max)
}

/** An empty card in night blue, and `shade` to lay night over part of it: stops are [place, strength]. */
export async function newCard() {
  await Promise.all([`80px Anton`, `700 40px "Barlow Condensed"`, `800 40px "Barlow Condensed"`].map((f) => document.fonts.load(f).catch(() => null)))
  const canvas = Object.assign(document.createElement('canvas'), { width: W, height: H })
  const ctx = canvas.getContext('2d')
  const shade = (x, y, w, h, stops, sideways) => {
    const g = sideways ? ctx.createLinearGradient(x, 0, x + w, 0) : ctx.createLinearGradient(0, y, 0, y + h)
    stops.forEach(([at, alpha]) => g.addColorStop(at, `rgba(${NIGHT}, ${alpha})`))
    ctx.fillStyle = g
    ctx.fillRect(x, y, w, h)
  }
  ctx.fillStyle = `rgb(${NIGHT})`
  ctx.fillRect(0, 0, W, H)
  return { canvas, ctx, shade }
}

export function signature(ctx, career) {
  text(ctx, 'FC Universe', EDGE, 1314, { size: 34, font: DISPLAY, upper: true })
  text(ctx, [career.name, career.game_version].filter(Boolean).join(', '), W - EDGE, 1312, { size: 30, color: DIM, align: 'right', max: 600 })
}
