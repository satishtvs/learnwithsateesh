/**
 * Privacy-friendly, first-party tracking. No cookies, no third party.
 *
 * - A random visitor id lives in this browser's localStorage only (it is never derived from anything about you).
 * - The ?src= tag from the link you arrived with is remembered for this browser session, so a sign-up or quiz
 *   later in the visit can be credited to the link.
 * - Browsers that send "Do Not Track" or "Global Privacy Control" are not tracked at all.
 * What is stored on the server is described on the Privacy page.
 */
const LS_VID = 'lws.vid'
const SS_SRC = 'lws.src'
const SS_VISITED = 'lws.visited'
const SRC_RE = /^[a-z0-9][a-z0-9_-]{0,31}$/

export type TrackType = 'visit' | 'part_view' | 'preview_start' | 'share_click'

export function trackingAllowed(): boolean {
  const nav = navigator as Navigator & { globalPrivacyControl?: boolean }
  return !(nav.doNotTrack === '1' || nav.globalPrivacyControl === true)
}

function randomId(): string {
  const bytes = new Uint8Array(12)
  crypto.getRandomValues(bytes)
  return Array.from(bytes, (b) => b.toString(36).padStart(2, '0')).join('').slice(0, 20)
}

let memoryVid: string | null = null
export function visitorId(): string {
  try {
    const have = window.localStorage.getItem(LS_VID)
    if (have && /^[A-Za-z0-9]{8,40}$/.test(have)) return have
    const id = randomId()
    window.localStorage.setItem(LS_VID, id)
    return id
  } catch {
    return (memoryVid ??= randomId()) // storage blocked: an id for this page load only
  }
}

let memorySrc: string | null = null
/** The ?src= tag for this session. Reads and remembers it from the current URL on first use. */
export function currentSrc(): string | null {
  const fromUrl = new URLSearchParams(window.location.search).get('src')?.trim().toLowerCase() ?? ''
  if (SRC_RE.test(fromUrl)) {
    memorySrc = fromUrl
    try {
      window.sessionStorage.setItem(SS_SRC, fromUrl)
    } catch {
      /* kept in memory only */
    }
    return fromUrl
  }
  if (memorySrc) return memorySrc
  try {
    const saved = window.sessionStorage.getItem(SS_SRC)
    return saved && SRC_RE.test(saved) ? saved : null
  } catch {
    return null
  }
}

/** Headers added to every API call, so the server can credit sign-ups and quiz attempts to the link. */
export function trackHeaders(): Record<string, string> {
  if (!trackingAllowed()) return {}
  const h: Record<string, string> = { 'X-LWS-Vid': visitorId() }
  const src = currentSrc()
  if (src) h['X-LWS-Src'] = src
  return h
}

export function track(type: TrackType, where: { course?: string; part?: string } = {}): void {
  if (!trackingAllowed()) return
  const body: Record<string, string> = { type, visitor_id: visitorId() }
  const src = currentSrc()
  if (src) body.src = src
  if (where.course) body.course = where.course
  if (where.part) body.part = where.part
  if (type === 'visit' && document.referrer) body.referrer = document.referrer.slice(0, 300)
  try {
    void fetch('/api/events', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      keepalive: true,
      credentials: 'same-origin',
    }).catch(() => {
      /* analytics must never get in the way */
    })
  } catch {
    /* ignore */
  }
}

/** One "visit" per browser session. */
export function trackVisitOnce(): void {
  try {
    if (window.sessionStorage.getItem(SS_VISITED)) return
    window.sessionStorage.setItem(SS_VISITED, '1')
  } catch {
    /* no session storage: count this page load */
  }
  track('visit')
}
