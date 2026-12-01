/** Growth pieces shared by the home, course and part pages: Share, Subscribe on YouTube, the Helpful heart. */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, Navigate, useLocation, useParams } from 'react-router-dom'
import { getSiteConfig, likePart, unlikePart, type Part } from './api'
import { track } from './track'
import { Icon } from './ui'

// ---------------------------------------------------------------- Share
/** The link to share: a server-rendered page with the right title and picture, which then opens the real page. */
function shareUrl(course: string, part?: string): string {
  const path = part ? `/share/part/${encodeURIComponent(course)}/${encodeURIComponent(part)}` : `/share/course/${encodeURIComponent(course)}`
  return `${window.location.origin}${path}?src=share`
}

/** Share on phones (the system share sheet); elsewhere copy the link and offer WhatsApp. */
export function ShareButton({ course, part, title, label = 'Share', block = false }: { course: string; part?: string; title: string; label?: string; block?: boolean }) {
  const [copied, setCopied] = useState(false)
  const url = shareUrl(course, part)
  async function share() {
    track('share_click', { course, part })
    try {
      if (navigator.share) {
        await navigator.share({ title, text: title, url })
        return
      }
      await navigator.clipboard.writeText(url)
      setCopied(true)
    } catch {
      setCopied(true) // clipboard blocked: the link and WhatsApp option below still work
    }
  }
  return (
    <span className="share-wrap">
      <button type="button" className={`btn ghost${block ? ' block' : ''}`} onClick={share} aria-label={`${label}: ${title}`}>
        <Icon name="share" size={15} /> {copied ? 'Link copied' : label}
      </button>
      {copied && (
        <span className="share-after small" role="status">
          <a href={`https://wa.me/?text=${encodeURIComponent(`${title} ${url}`)}`} target="_blank" rel="noreferrer noopener">Send on WhatsApp</a>
          <button type="button" className="link-btn" onClick={() => setCopied(false)} aria-label="Dismiss">Done</button>
        </span>
      )}
    </span>
  )
}

/** /share/... opened inside the app (nginx not yet serving the server-rendered page): go to the real page. */
export function ShareRedirect({ kind }: { kind: 'course' | 'part' }) {
  const { slug = '', partSlug = '' } = useParams()
  const loc = useLocation()
  const to = kind === 'part' ? `/courses/${slug}/parts/${partSlug}` : `/courses/${slug}`
  return <Navigate to={`${to}${loc.search}`} replace />
}

// ---------------------------------------------------------------- Student channels
/** "Join on WhatsApp" and "Join on Telegram": each shows only when its link is set on the server. */
export function ChannelButtons({ className = '' }: { className?: string }) {
  const cfg = useQuery({ queryKey: ['site-config'], queryFn: getSiteConfig, staleTime: Infinity })
  const wa = cfg.data?.whatsapp_channel_url
  const tg = cfg.data?.telegram_channel_url
  if (!wa && !tg) return null
  return (
    <>
      {wa && (
        <a className={`btn wa ${className}`} href={wa} target="_blank" rel="noreferrer noopener" aria-label="Join our WhatsApp channel (opens WhatsApp in a new tab)">
          <Icon name="whatsapp" size={17} /> Join on WhatsApp
        </a>
      )}
      {tg && (
        <a className={`btn tg ${className}`} href={tg} target="_blank" rel="noreferrer noopener" aria-label="Join our Telegram channel (opens Telegram in a new tab)">
          <Icon name="telegram" size={17} /> Join on Telegram
        </a>
      )}
    </>
  )
}

// ---------------------------------------------------------------- Subscribe on YouTube
/** A plain link to the channel with the "confirm subscription" prompt. No Google sign-in, no Google script on our page. */
export function SubscribeButton({ className = '' }: { className?: string }) {
  const cfg = useQuery({ queryKey: ['site-config'], queryFn: getSiteConfig, staleTime: Infinity, retry: false })
  const id = cfg.data?.youtube_channel_id
  const handle = cfg.data?.youtube_handle || 'learnwithsateesh'
  const href = id ? `https://www.youtube.com/channel/${id}?sub_confirmation=1` : `https://www.youtube.com/@${handle}?sub_confirmation=1`
  return (
    <a className={`btn yt ${className}`} href={href} target="_blank" rel="noreferrer noopener" aria-label="Subscribe on YouTube (opens YouTube in a new tab)">
      <Icon name="youtube" size={17} /> Subscribe on YouTube
    </a>
  )
}

// ---------------------------------------------------------------- Helpful heart + like on YouTube
export function LikeBar({ part, courseSlug, partSlug, signedIn, staff }: { part: Part; courseSlug: string; partSlug: string; signedIn: boolean; staff: boolean }) {
  const qc = useQueryClient()
  const loc = useLocation()
  const [prompt, setPrompt] = useState(false)
  // Optimistic: the heart flips at once and is put back if the server refuses.
  const key = ['part', courseSlug, partSlug]
  const toggle = useMutation({
    mutationFn: (to: boolean) => (to ? likePart(part.id) : unlikePart(part.id)),
    onMutate: (to) => {
      const patch = (p: Part | undefined) => (p ? { ...p, liked: to, like_count: Math.max(0, p.like_count + (to ? 1 : -1)) } : p)
      const prev = qc.getQueriesData<Part>({ queryKey: key })
      qc.setQueriesData<Part>({ queryKey: key }, patch)
      return { prev }
    },
    onError: (_e, _to, ctx) => ctx?.prev.forEach(([k, v]) => qc.setQueryData(k, v)),
    onSettled: () => qc.invalidateQueries({ queryKey: key }),
  })
  function onClick() {
    if (!signedIn) return setPrompt((v) => !v)
    if (staff) return
    toggle.mutate(!part.liked)
  }
  return (
    <div className="like-bar">
      <div className="like-row">
        <button
          type="button"
          className={`btn ghost heart${part.liked ? ' on' : ''}`}
          aria-pressed={part.liked}
          aria-label={`${part.liked ? 'Remove your Helpful mark' : 'Mark this part as helpful'}. ${part.like_count} ${part.like_count === 1 ? 'person finds' : 'people find'} it helpful`}
          onClick={onClick}
          title={staff ? 'Instructor accounts cannot like parts' : undefined}
        >
          <Icon name="heart" size={16} /> Helpful{part.like_count > 0 && <span className="count" aria-hidden="true">{part.like_count}</span>}
        </button>
        <a className="btn ghost" href={`https://www.youtube.com/watch?v=${part.youtube_id}`} target="_blank" rel="noreferrer noopener" aria-label="Like this video on YouTube (opens YouTube in a new tab)">
          <Icon name="external" size={15} /> Like on YouTube
        </a>
        <SubscribeButton />
        <ChannelButtons />
      </div>
      {prompt && !signedIn && (
        <p className="like-prompt note small" role="status">
          <Link to="/register" state={{ from: loc.pathname }}>Create a free account</Link> or <Link to="/login" state={{ from: loc.pathname }}>sign in</Link> to
          mark this part as helpful. You will come straight back here.
        </p>
      )}
    </div>
  )
}
