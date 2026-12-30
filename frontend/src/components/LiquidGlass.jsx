import { useEffect, useId, useRef, useState } from 'react'

// Only Chromium can run an SVG filter on what lies behind an element. Elsewhere the glass is
// frosted but doesn't bend anything.
const BENDS = typeof navigator !== 'undefined' && Boolean(navigator.userAgentData?.brands?.some((b) => b.brand === 'Chromium'))

/**
 * How far each point of a rounded pane of glass shifts what is seen through it, as an image:
 * red is sideways, green is up and down, mid-grey is no shift. The flat middle is clear and the
 * rounded rim pulls the picture inwards, like the edge of a lens.
 */
function lensMap(width, height, radius, rim) {
  const w = Math.ceil(width / 2), h = Math.ceil(height / 2), r = Math.min(radius / 2, w / 2, h / 2), depth = rim / 2
  const canvas = document.createElement('canvas')
  canvas.width = w
  canvas.height = h
  const ctx = canvas.getContext('2d')
  const img = ctx.createImageData(w, h)
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      // Nearest point of the inner rectangle the corners are drawn around
      const dx = x + 0.5 - Math.min(Math.max(x + 0.5, r), w - r)
      const dy = y + 0.5 - Math.min(Math.max(y + 0.5, r), h - r)
      const out = Math.hypot(dx, dy)
      let nx = 0, ny = 0, inside
      if (out > 0) {
        inside = r - out
        nx = dx / out
        ny = dy / out
      } else {
        const sides = [[x, -1, 0], [w - x, 1, 0], [y, 0, -1], [h - y, 0, 1]].sort((a, b) => a[0] - b[0])
        ;[inside, nx, ny] = sides[0]
      }
      const t = Math.max(0, Math.min(1, 1 - inside / depth))
      const bend = 1 - Math.sqrt(1 - t * t) // the profile of a quarter circle
      const i = (y * w + x) * 4
      img.data[i] = 128 - nx * bend * 127
      img.data[i + 1] = 128 - ny * bend * 127
      img.data[i + 2] = 128
      img.data[i + 3] = 255
    }
  }
  ctx.putImageData(img, 0, 0)
  return canvas.toDataURL()
}

/** Sheet of glass that fills its (positioned) parent, behind the parent's content. */
export default function LiquidGlass({ radius = 28, rim = 26, blur = 3, className = '' }) {
  const id = `glass${useId().replace(/[^a-z0-9]/gi, '')}`
  const ref = useRef(null)
  const [lens, setLens] = useState(null)

  useEffect(() => {
    if (!BENDS) return
    let timer
    const measure = () => {
      const { offsetWidth: w, offsetHeight: h } = ref.current || {}
      if (w && h) setLens({ w, h, href: lensMap(w, h, radius, rim) })
    }
    const watch = new ResizeObserver(() => { clearTimeout(timer); timer = setTimeout(measure, 80) })
    watch.observe(ref.current)
    return () => { clearTimeout(timer); watch.disconnect() }
  }, [radius, rim])

  const frost = `blur(${lens ? blur : blur * 2.5}px) saturate(1.7)`
  return (
    <>
      {lens && (
        <svg aria-hidden="true" width="0" height="0" className="absolute">
          <filter id={id} x="0" y="0" width={lens.w} height={lens.h} filterUnits="userSpaceOnUse" colorInterpolationFilters="sRGB">
            <feImage href={lens.href} x="0" y="0" width={lens.w} height={lens.h} preserveAspectRatio="none" result="map" />
            <feDisplacementMap in="SourceGraphic" in2="map" scale={rim * 2.6} xChannelSelector="R" yChannelSelector="G" />
          </filter>
        </svg>
      )}
      <div
        ref={ref}
        aria-hidden="true"
        className={`glass pointer-events-none absolute inset-0 ${className}`}
        style={{ borderRadius: radius, '--glass': lens ? `${frost} url(#${id})` : frost }}
      />
    </>
  )
}
