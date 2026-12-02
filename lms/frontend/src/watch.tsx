import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { reportWatch, type WatchResult } from './api'
import { Icon } from './ui'

/** Minimal slice of the YouTube IFrame Player API that we use. */
interface YTPlayer {
  getDuration(): number
  getCurrentTime(): number
  seekTo(seconds: number, allowSeekAhead: boolean): void
  destroy(): void
}
interface YTApi {
  Player: new (
    el: HTMLElement,
    opts: {
      videoId: string
      host?: string
      playerVars?: Record<string, number | string>
      events?: {
        onReady?: () => void
        onStateChange?: (e: { data: number }) => void
      }
    },
  ) => YTPlayer
}
declare global {
  interface Window {
    YT?: YTApi
    onYouTubeIframeAPIReady?: () => void
  }
}

let apiPromise: Promise<YTApi> | null = null
function loadYouTubeApi(): Promise<YTApi> {
  if (window.YT?.Player) return Promise.resolve(window.YT)
  if (!apiPromise) {
    apiPromise = new Promise<YTApi>((resolve, reject) => {
      const prev = window.onYouTubeIframeAPIReady
      window.onYouTubeIframeAPIReady = () => {
        prev?.()
        if (window.YT) resolve(window.YT)
      }
      const s = document.createElement('script')
      s.src = 'https://www.youtube.com/iframe_api'
      s.onerror = () => {
        apiPromise = null
        reject(new Error('YouTube player could not load'))
      }
      document.head.appendChild(s)
    })
  }
  return apiPromise
}

const ENDED = 0
const PLAYING = 1
const BUFFERING = 3
const SEND_EVERY_S = 15 // report to the server every 15 seconds of playing (and on pause or leaving)
const LOCAL_EVERY_MS = 5000 // remember the position in this browser every 5 seconds
const BLOCK_S = 5 // the video is counted in 5-second blocks; each block counts once however often it is played
const MIN_RESUME_S = 10 // left closer to the start than this: just start from the beginning
const END_MARGIN_S = 20 // left this close to the end: the video was finished, start from the beginning

/** The 5-second blocks played, from the server's base64 bitmap. */
function decodeBlocks(b64: string | null): Set<number> {
  const out = new Set<number>()
  if (!b64) return out
  try {
    const raw = atob(b64)
    for (let byte = 0; byte < raw.length; byte++) {
      const v = raw.charCodeAt(byte)
      for (let bit = 0; bit < 8; bit++) if (v & (1 << bit)) out.add(byte * 8 + bit)
    }
  } catch {
    /* unreadable: start counting afresh */
  }
  return out
}

function coveredSeconds(blocks: Set<number>, duration: number): number {
  let total = 0
  for (const i of blocks) if (i * BLOCK_S < duration) total += Math.min(BLOCK_S, duration - i * BLOCK_S)
  return total
}

/** 754 -> "12:34", 3725 -> "1:02:05" */
export function clock(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds))
  const h = Math.floor(s / 3600)
  const m = Math.floor((s % 3600) / 60)
  const ss = String(s % 60).padStart(2, '0')
  return h ? `${h}:${String(m).padStart(2, '0')}:${ss}` : `${m}:${ss}`
}

// The position is also kept in this browser, so visitors (and anyone offline for a moment) resume too.
const localKey = (videoId: string) => `lws.pos.${videoId}`
function readLocal(videoId: string): { s: number; t: number } | null {
  try {
    const v = JSON.parse(localStorage.getItem(localKey(videoId)) || 'null')
    if (v && typeof v.s === 'number' && typeof v.t === 'number') return v
  } catch {
    /* storage blocked */
  }
  return null
}
function writeLocal(videoId: string, seconds: number) {
  try {
    localStorage.setItem(localKey(videoId), JSON.stringify({ s: Math.floor(seconds), t: Date.now() }))
  } catch {
    /* storage blocked */
  }
}

/** Where to start: the more recent of the server's position and this browser's; 0 near the start or the end. */
function pickResume(server: number, serverAt: string | null, videoId: string, duration: number): number {
  const local = readLocal(videoId)
  const serverTime = serverAt ? Date.parse(serverAt) : 0
  let pos = server || 0
  if (local && (!serverTime || local.t > serverTime)) pos = local.s
  if (pos < MIN_RESUME_S) return 0
  if (duration && pos > duration - END_MARGIN_S) return 0
  return Math.floor(pos)
}

/**
 * The lesson video. It resumes where the learner left it (saved on the server for a signed-in student, and in this
 * browser for everyone). For a signed-in student it also records which 5-second blocks were really played (seeking
 * ahead earns nothing, playing a block again adds nothing) and reports them, so the server can decide when the video
 * counts as watched. While the video plays, leaving the page asks for confirmation first.
 */
export function WatchedVideo({
  course,
  part,
  videoId,
  title,
  track,
  alreadyWatched,
  initialSeconds,
  initialMap,
  initialPosition,
  initialPositionAt,
  knownDuration,
  onResult,
  onPlay,
}: {
  course: string
  part: string
  videoId: string
  title: string
  track: boolean
  /** The server already counts this video as watched (90% reached once); that never goes back. */
  alreadyWatched: boolean
  initialSeconds: number
  initialMap: string | null
  initialPosition: number
  initialPositionAt: string | null
  knownDuration: number | null
  onResult: (r: WatchResult) => void
  /** Called the first time the video starts playing (used to count free-preview starts for visitors). */
  onPlay?: () => void
}) {
  const host = useRef<HTMLDivElement>(null)
  const playerRef = useRef<YTPlayer | null>(null)
  const navigate = useNavigate()
  const [resumeAt] = useState(() => pickResume(initialPosition, initialPositionAt, videoId, knownDuration ?? 0))
  const [showResume, setShowResume] = useState(resumeAt > 0)
  const [seconds, setSeconds] = useState(() =>
    Math.max(initialSeconds, coveredSeconds(decodeBlocks(initialMap), knownDuration ?? Infinity)),
  )
  const [duration, setDuration] = useState(knownDuration ?? 0)
  const [failed, setFailed] = useState(false)
  const [playing, setPlaying] = useState(false)
  const [leaveTo, setLeaveTo] = useState<{ href: string; at: number } | null>(null)
  const [watchedFull, setWatchedFull] = useState(alreadyWatched) // stays true: re-watching never undoes it
  const onResultRef = useRef(onResult)
  onResultRef.current = onResult
  const onPlayRef = useRef(onPlay)
  onPlayRef.current = onPlay

  useEffect(() => {
    let player: YTPlayer | null = null
    let timer = 0
    let dead = false
    let isPlaying = false
    let started = false
    let ended = false
    let dur = 0
    let sinceSend = 0
    let lastLocal = 0
    let sentPos = -1
    const blocks = decodeBlocks(initialMap)
    let pending: number[] = [] // blocks played since the last report

    const position = () => {
      if (ended) return 0 // finished: next time starts from the beginning
      try {
        return player?.getCurrentTime() ?? 0
      } catch {
        return 0
      }
    }
    const saveLocal = () => {
      if (player) writeLocal(videoId, position())
    }
    const send = async () => {
      if (!track || dur < 30 || !player) return
      const pos = position()
      if (!pending.length && Math.abs(pos - sentPos) < 2) return
      const batch = pending
      pending = []
      sentPos = pos
      try {
        const r = await reportWatch(course, part, { covered: batch, position: pos, duration: dur, seconds: coveredSeconds(blocks, dur) })
        // The server holds every block watched so far (other devices and tabs too): show that.
        for (const b of decodeBlocks(r.watched_map)) blocks.add(b)
        setSeconds(Math.max(initialSeconds, r.watched_seconds, coveredSeconds(blocks, dur)))
        if (r.watched) setWatchedFull(true)
        onResultRef.current(r)
      } catch {
        pending = batch.concat(pending) // try again at the next report
        sentPos = -1
      }
    }
    const tick = () => {
      if (!isPlaying || !player) return
      const t = position()
      const b = Math.floor(t / BLOCK_S)
      if (track && !blocks.has(b) && (!dur || b * BLOCK_S < dur)) {
        blocks.add(b)
        pending.push(b)
        setSeconds(Math.max(initialSeconds, coveredSeconds(blocks, dur || Infinity)))
      }
      if (Date.now() - lastLocal >= LOCAL_EVERY_MS) {
        lastLocal = Date.now()
        writeLocal(videoId, t)
      }
      if (++sinceSend >= SEND_EVERY_S) {
        sinceSend = 0
        void send()
      }
    }

    loadYouTubeApi()
      .then((YT) => {
        if (dead || !host.current) return
        const mount = document.createElement('div')
        host.current.appendChild(mount)
        player = new YT.Player(mount, {
          videoId,
          host: 'https://www.youtube-nocookie.com',
          playerVars: { rel: 0, modestbranding: 1, playsinline: 1, ...(resumeAt ? { start: resumeAt } : {}) },
          events: {
            onReady: () => {
              dur = player?.getDuration() || 0
              setDuration(dur)
            },
            onStateChange: (e) => {
              if (!dur && player) {
                dur = player.getDuration() || 0
                setDuration(dur)
              }
              isPlaying = e.data === PLAYING
              setPlaying(isPlaying || e.data === BUFFERING) // a short buffering pause still counts for the leave prompt
              if (isPlaying) {
                ended = false
                if (!started) {
                  started = true
                  onPlayRef.current?.()
                }
              }
              if (e.data === ENDED) {
                ended = true
                setShowResume(false)
              }
              if (!isPlaying) {
                saveLocal()
                void send()
              }
            },
          },
        })
        playerRef.current = player
        timer = window.setInterval(tick, 1000)
      })
      .catch(() => setFailed(true))

    const leaving = () => {
      saveLocal()
      void send()
    }
    const hidden = () => {
      if (document.visibilityState === 'hidden') leaving()
    }
    window.addEventListener('pagehide', leaving)
    document.addEventListener('visibilitychange', hidden)
    return () => {
      dead = true
      window.clearInterval(timer)
      window.removeEventListener('pagehide', leaving)
      document.removeEventListener('visibilitychange', hidden)
      leaving() // reads the position before the player goes away
      try {
        player?.destroy()
      } catch {
        /* already gone */
      }
      playerRef.current = null
      if (host.current) host.current.innerHTML = ''
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [track, course, part, videoId])

  // While the video is playing, ask before leaving the page: links inside the site open a dialog first; closing the
  // tab, reloading or going to another site gets the browser's own "Leave site?" prompt.
  useEffect(() => {
    if (!playing) return
    const onClick = (ev: MouseEvent) => {
      if (ev.defaultPrevented || ev.button !== 0 || ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey) return
      const a = (ev.target as Element | null)?.closest?.('a[href]') as HTMLAnchorElement | null
      if (!a || (a.target && a.target !== '_self') || a.hasAttribute('download')) return
      const url = new URL(a.href, window.location.href)
      if (url.origin !== window.location.origin) return // another site in this tab: the browser prompt asks
      if (url.pathname === window.location.pathname && url.search === window.location.search) return
      ev.preventDefault()
      ev.stopPropagation() // before React Router's link handler
      let at = 0
      try {
        at = playerRef.current?.getCurrentTime() ?? 0
      } catch {
        /* player gone */
      }
      setLeaveTo({ href: url.pathname + url.search + url.hash, at })
    }
    const onBeforeUnload = (ev: BeforeUnloadEvent) => {
      ev.preventDefault()
      ev.returnValue = ''
    }
    document.addEventListener('click', onClick, true)
    window.addEventListener('beforeunload', onBeforeUnload)
    return () => {
      document.removeEventListener('click', onClick, true)
      window.removeEventListener('beforeunload', onBeforeUnload)
    }
  }, [playing])

  const startOver = () => {
    try {
      playerRef.current?.seekTo(0, true)
    } catch {
      /* player not ready */
    }
    setShowResume(false)
  }

  if (failed) {
    return (
      <div className="video">
        <iframe
          src={`https://www.youtube-nocookie.com/embed/${videoId}${resumeAt ? `?start=${resumeAt}` : ''}`}
          title={title}
          allow="accelerometer; encrypted-media; gyroscope; picture-in-picture; fullscreen"
          referrerPolicy="strict-origin-when-cross-origin"
          allowFullScreen
        />
      </div>
    )
  }
  const pct = duration ? Math.min(100, Math.round((100 * seconds) / duration)) : 0
  return (
    <>
      <div className="video" ref={host} aria-label={title} />
      {showResume && (
        <p className="resume-note small">
          <Icon name="play" size={14} /> Continuing from where you left off ({clock(resumeAt)}).{' '}
          <button type="button" className="link-btn" onClick={startOver}>Start from the beginning</button>
        </p>
      )}
      {track && (watchedFull ? (
        <p className="small watch-note watched-full">
          <Icon name="check" size={14} /> You have already watched this video fully. Watching it again is for revision and
          does not change your progress.
        </p>
      ) : duration > 0 && (
        <p className="muted small watch-note">Watched {pct}%. The video counts once you have watched at least 90%.</p>
      ))}
      {leaveTo && (
        <LeaveDialog
          at={leaveTo.at}
          onStay={() => setLeaveTo(null)}
          onLeave={() => {
            const href = leaveTo.href
            setLeaveTo(null)
            navigate(href)
          }}
        />
      )}
    </>
  )
}

function LeaveDialog({ at, onStay, onLeave }: { at: number; onStay: () => void; onLeave: () => void }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const d = ref.current
    if (d && !d.open) d.showModal()
    return () => d?.close()
  }, [])
  return (
    <dialog
      ref={ref}
      className="leave-dialog"
      aria-labelledby="leave-h"
      aria-describedby="leave-d"
      onCancel={(e) => {
        e.preventDefault() // Esc means "keep watching"
        onStay()
      }}
    >
      <h2 id="leave-h">Leave this video?</h2>
      <p id="leave-d">
        The video is still playing. Your place{at >= 1 ? ` (${clock(at)})` : ''} is saved, so next time it continues from
        there.
      </p>
      <div className="leave-actions">
        <button type="button" className="btn ghost" onClick={onLeave}>Leave</button>
        <button type="button" className="btn" autoFocus onClick={onStay}>Keep watching</button>
      </div>
    </dialog>
  )
}
