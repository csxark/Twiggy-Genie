import {
  useEffect,
  useRef,
  useState,
  type CSSProperties,
  type PointerEvent as ReactPointerEvent,
  type ReactNode,
} from 'react'

function prefersReducedMotion(): boolean {
  if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return false
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches
}

function isTouchOnly(): boolean {
  if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return false
  return window.matchMedia('(hover: none) and (pointer: coarse)').matches
}

// Single shared scroll metric cache to avoid forced layout reflows on every scroll tick.
let cachedMaxScroll = 1
function refreshMaxScroll() {
  if (typeof document === 'undefined') return
  cachedMaxScroll = Math.max(1, document.documentElement.scrollHeight - window.innerHeight)
}

function getScrollProgress(): number {
  if (typeof window === 'undefined') return 0
  return Math.min(1, Math.max(0, window.scrollY / cachedMaxScroll))
}

const scrollSubscribers = new Set<() => void>()
let scrollRaf = 0
let scrollAttached = false
let resizeObserver: ResizeObserver | null = null

function flushScroll() {
  scrollRaf = 0
  scrollSubscribers.forEach((fn) => fn())
}

function onSharedScroll() {
  if (!scrollRaf) scrollRaf = requestAnimationFrame(flushScroll)
}

function onSharedResize() {
  refreshMaxScroll()
  onSharedScroll()
}

function subscribeScroll(fn: () => void): () => void {
  scrollSubscribers.add(fn)
  if (!scrollAttached && typeof window !== 'undefined') {
    scrollAttached = true
    refreshMaxScroll()
    window.addEventListener('scroll', onSharedScroll, { passive: true })
    window.addEventListener('resize', onSharedResize, { passive: true })
    window.addEventListener('load', onSharedResize, { passive: true })
    if (typeof ResizeObserver !== 'undefined') {
      resizeObserver = new ResizeObserver(() => {
        refreshMaxScroll()
      })
      resizeObserver.observe(document.documentElement)
    }
  }
  fn()
  return () => {
    scrollSubscribers.delete(fn)
    if (scrollSubscribers.size === 0 && scrollAttached && typeof window !== 'undefined') {
      scrollAttached = false
      if (scrollRaf) {
        cancelAnimationFrame(scrollRaf)
        scrollRaf = 0
      }
      window.removeEventListener('scroll', onSharedScroll)
      window.removeEventListener('resize', onSharedResize)
      window.removeEventListener('load', onSharedResize)
      resizeObserver?.disconnect()
      resizeObserver = null
    }
  }
}

/**
 * Razor-thin reading progress rail driven by the shared rAF scroll bus.
 */
export function ScrollProgressRail({ className = '' }: { className?: string }) {
  const barRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (prefersReducedMotion()) return
    return subscribeScroll(() => {
      const el = barRef.current
      if (!el) return
      el.style.transform = `scaleX(${getScrollProgress().toFixed(4)})`
    })
  }, [])

  return (
    <div className={`scroll-progress-track ${className}`} aria-hidden="true">
      <div ref={barRef} className="scroll-progress-fill" />
    </div>
  )
}

export type RevealVariant = 'tilt-up' | 'flip' | 'left' | 'right' | 'scale'

/**
 * 3D perspective on-scroll reveal powered by IntersectionObserver + safety check
 * so elements can never get stuck invisible on fast scrolls or short viewports.
 */
export function ScrollReveal3D({
  children,
  variant = 'tilt-up',
  delay = 0,
  immediate = false,
  className = '',
  style,
}: {
  children: ReactNode
  variant?: RevealVariant
  delay?: number
  immediate?: boolean
  className?: string
  style?: CSSProperties
}) {
  const ref = useRef<HTMLDivElement>(null)
  const [visible, setVisible] = useState(
    () => immediate || typeof IntersectionObserver === 'undefined' || prefersReducedMotion()
  )

  useEffect(() => {
    if (visible) return
    const node = ref.current
    if (!node) return

    const reveal = () => setVisible(true)

    // Immediately reveal if already inside or above the viewport on mount.
    const rect = node.getBoundingClientRect()
    if (rect.top < (window.innerHeight || 900) + 80) {
      const id = requestAnimationFrame(reveal)
      return () => cancelAnimationFrame(id)
    }

    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting || entry.boundingClientRect.top < window.innerHeight)) {
          reveal()
          observer.disconnect()
        }
      },
      { threshold: 0.01, rootMargin: '80px 0px 80px 0px' }
    )
    observer.observe(node)

    // Extra safety net: if the user scrolls rapidly past this node, reveal it.
    const unsub = subscribeScroll(() => {
      const r = node.getBoundingClientRect()
      if (r.top < (window.innerHeight || 900) + 80) {
        reveal()
        observer.disconnect()
        unsub()
      }
    })

    return () => {
      observer.disconnect()
      unsub()
    }
  }, [visible])

  return (
    <div
      ref={ref}
      className={`scroll-reveal-3d reveal-${variant} ${visible ? 'is-visible' : ''} ${className}`}
      style={{ transitionDelay: visible && delay ? `${delay}ms` : '0ms', ...style }}
    >
      {children}
    </div>
  )
}

/**
 * Continuous scroll-driven 3D parallax layer (1:1 rAF transform, zero competing CSS transition).
 */
export function ParallaxDepth({
  children,
  speed = 0.12,
  rotateX = 0,
  rotateZ = 0,
  className = '',
  style,
}: {
  children: ReactNode
  speed?: number
  rotateX?: number
  rotateZ?: number
  className?: string
  style?: CSSProperties
}) {
  const ref = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (prefersReducedMotion()) return
    return subscribeScroll(() => {
      const el = ref.current
      if (!el) return
      const rect = el.getBoundingClientRect()
      const viewportH = window.innerHeight || 900
      // Skip compositor work when far offscreen.
      if (rect.bottom < -220 || rect.top > viewportH + 220) return
      const centerDelta = (rect.top + rect.height / 2 - viewportH / 2) / viewportH
      const clamped = Math.max(-1.1, Math.min(1.1, centerDelta))
      const y = (-clamped * speed * 130).toFixed(2)
      const rx = (clamped * rotateX).toFixed(2)
      const rz = (clamped * rotateZ).toFixed(2)
      el.style.transform = `perspective(1100px) translate3d(0, ${y}px, 0) rotateX(${rx}deg) rotateZ(${rz}deg)`
    })
  }, [speed, rotateX, rotateZ])

  return (
    <div ref={ref} className={`parallax-depth ${className}`} style={style}>
      {children}
    </div>
  )
}

/**
 * Scroll-reactive editorial ribbon that glides horizontally with vertical scroll.
 */
export function ScrollRibbon({ items, className = '' }: { items: string[]; className?: string }) {
  const trackRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (prefersReducedMotion()) return
    return subscribeScroll(() => {
      const el = trackRef.current
      if (!el) return
      const offset = (-getScrollProgress() * 24).toFixed(3)
      el.style.transform = `translate3d(${offset}%, 0, 0)`
    })
  }, [])

  const repeated = [...items, ...items, ...items]
  return (
    <div className={`scroll-ribbon ${className}`} aria-hidden="true">
      <div ref={trackRef} className="scroll-ribbon-track">
        {repeated.map((label, index) => (
          <span className="scroll-ribbon-item" key={`${label}-${index}`}>
            {label}
            <i />
          </span>
        ))}
      </div>
    </div>
  )
}

/**
 * Lightweight 3D perspective card wrapper with rAF-throttled pointer tilt & cached rect.
 * Zero competing CSS transition while hovering so movement stays silky at 60–120fps.
 */
export function Tilt3DCard({
  children,
  maxTilt = 5,
  showGlare = true,
  className = '',
  disabled = false,
}: {
  children: ReactNode
  maxTilt?: number
  showGlare?: boolean
  className?: string
  disabled?: boolean
}) {
  const ref = useRef<HTMLDivElement>(null)
  const glareRef = useRef<HTMLDivElement>(null)
  const rectRef = useRef<DOMRect | null>(null)
  const rafRef = useRef(0)
  const pointRef = useRef<{ x: number; y: number } | null>(null)

  useEffect(() => () => {
    if (rafRef.current) cancelAnimationFrame(rafRef.current)
  }, [])

  const handleEnter = () => {
    if (disabled || prefersReducedMotion() || isTouchOnly()) return
    const el = ref.current
    if (!el) return
    rectRef.current = el.getBoundingClientRect()
    el.style.transition = 'transform 90ms ease-out'
  }

  const applyTilt = () => {
    rafRef.current = 0
    const el = ref.current
    const pt = pointRef.current
    const rect = rectRef.current
    if (!el || !pt || !rect || rect.width === 0 || rect.height === 0) return
    const px = Math.min(1, Math.max(0, (pt.x - rect.left) / rect.width))
    const py = Math.min(1, Math.max(0, (pt.y - rect.top) / rect.height))
    const ry = ((px - 0.5) * maxTilt * 2).toFixed(2)
    const rx = ((0.5 - py) * maxTilt * 2).toFixed(2)
    el.style.transform = `perspective(950px) rotateX(${rx}deg) rotateY(${ry}deg)`
    if (showGlare && glareRef.current) {
      glareRef.current.style.opacity = '1'
      glareRef.current.style.background = `radial-gradient(circle at ${(px * 100).toFixed(1)}% ${(py * 100).toFixed(1)}%, rgba(255, 250, 238, 0.28), transparent 58%)`
    }
  }

  const handleMove = (event: ReactPointerEvent<HTMLDivElement>) => {
    if (disabled || prefersReducedMotion() || isTouchOnly()) return
    if (!rectRef.current && ref.current) rectRef.current = ref.current.getBoundingClientRect()
    pointRef.current = { x: event.clientX, y: event.clientY }
    if (!rafRef.current) rafRef.current = requestAnimationFrame(applyTilt)
  }

  const handleLeave = () => {
    if (rafRef.current) {
      cancelAnimationFrame(rafRef.current)
      rafRef.current = 0
    }
    rectRef.current = null
    pointRef.current = null
    const el = ref.current
    if (el) {
      el.style.transition = 'transform 380ms cubic-bezier(0.22, 1, 0.36, 1)'
      el.style.transform = 'perspective(950px) rotateX(0deg) rotateY(0deg)'
    }
    if (showGlare && glareRef.current) glareRef.current.style.opacity = '0'
  }

  return (
    <div
      ref={ref}
      className={`tilt-3d-shell ${className}`}
      onPointerEnter={handleEnter}
      onPointerMove={handleMove}
      onPointerLeave={handleLeave}
    >
      {children}
      {showGlare && <div ref={glareRef} className="tilt-3d-glare" aria-hidden="true" />}
    </div>
  )
}
