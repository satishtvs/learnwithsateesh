import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { growth, type Growth, type GrowthPartRow, type GrowthYouTube } from './api'
import { Gate } from './admin'
import { useAuth } from './auth'
import { usePageMeta } from './meta'
import { Icon, Loading, PageHeader, type IconName } from './ui'

const PERIODS = [7, 30, 90] as const
const nf = new Intl.NumberFormat('en-IN')

function Tile({ icon, tone, label, value }: { icon: IconName; tone: string; label: string; value: string | number }) {
  return (
    <div className="stat">
      <span className={`stat-ico ${tone}`}><Icon name={icon} size={20} /></span>
      <div><strong>{typeof value === 'number' ? nf.format(value) : value}</strong><span>{label}</span></div>
    </div>
  )
}

/** Signups per day as plain SVG bars (no chart library). */
function SignupChart({ data }: { data: Growth['signups_per_day'] }) {
  const W = 600
  const H = 140
  const PAD = { l: 26, r: 6, t: 8, b: 20 }
  const max = Math.max(1, ...data.map((d) => d.count))
  const top = max <= 4 ? max : Math.ceil(max / 2) * 2
  const bw = (W - PAD.l - PAD.r) / Math.max(1, data.length)
  const total = data.reduce((a, d) => a + d.count, 0)
  const y = (v: number) => PAD.t + (H - PAD.t - PAD.b) * (1 - v / top)
  const labelEvery = Math.ceil(data.length / 6)
  return (
    <figure className="chart">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Sign-ups per day, ${total} in total over ${data.length} days`} className="chart-svg">
        {[0, top / 2, top].map((v) => (
          <g key={v}>
            <line x1={PAD.l} x2={W - PAD.r} y1={y(v)} y2={y(v)} className="chart-grid" />
            <text x={PAD.l - 4} y={y(v) + 4} textAnchor="end" className="chart-axis">{Math.round(v)}</text>
          </g>
        ))}
        {data.map((d, i) => {
          const h = (H - PAD.t - PAD.b) * (d.count / top)
          return (
            <g key={d.date}>
              <rect x={PAD.l + i * bw + bw * 0.15} y={H - PAD.b - h} width={Math.max(1, bw * 0.7)} height={h} rx={2} className="chart-bar">
                <title>{`${d.date}: ${d.count} sign-up${d.count === 1 ? '' : 's'}`}</title>
              </rect>
              {i % labelEvery === 0 && (
                <text x={PAD.l + i * bw + bw / 2} y={H - 5} textAnchor="middle" className="chart-axis">{d.date.slice(5)}</text>
              )}
            </g>
          )
        })}
      </svg>
      <figcaption className="muted small">{total} sign-up{total === 1 ? '' : 's'} in this period</figcaption>
    </figure>
  )
}

function PartTable({ rows, empty, columns }: { rows: GrowthPartRow[]; empty: string; columns: 'views' | 'rate' | 'helpful' }) {
  if (!rows.length) return <p className="muted small">{empty}</p>
  return (
    <div className="table-wrap">
      <table className="tbl">
        <thead>
          <tr>
            <th>Part</th>
            <th>Views</th>
            {columns === 'views' && <th>Completed</th>}
            {columns === 'rate' && <th>Completion</th>}
            {columns === 'helpful' && <th>Helpful</th>}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.part_id}>
              <td><Link to={`/courses/${r.course_slug}/parts/${r.part_slug}`}>{r.title}</Link><br /><small className="muted">{r.course_title.split(':')[0]}</small></td>
              <td>{r.views}</td>
              {columns === 'views' && <td>{r.completions}{r.completion_rate !== null && <small className="muted"> ({r.completion_rate}%)</small>}</td>}
              {columns === 'rate' && <td>{r.completion_rate}%<small className="muted"> ({r.completions} of {r.views})</small></td>}
              {columns === 'helpful' && <td>{r.helpful_ratio}%<small className="muted"> ({r.likes} like{r.likes === 1 ? '' : 's'})</small></td>}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function Platform({ days }: { days: number }) {
  const { data, isLoading, isError } = useQuery({ queryKey: ['admin', 'growth', days], queryFn: () => growth.summary(days) })
  if (isLoading) return <Loading />
  if (isError || !data) return <p className="error" role="alert">Could not load the numbers.</p>
  const t = data.totals
  const since = data.tracking_started ? new Date(data.tracking_started) : null
  return (
    <>
      <section className="stats" aria-label="This platform">
        <Tile icon="eye" tone="navy" label="Visitors" value={t.visitors} />
        <Tile icon="learning" tone="orange" label="Sign-ups" value={t.signups} />
        <Tile icon="play" tone="violet" label="Free previews started" value={t.preview_starts} />
        <Tile icon="check" tone="green" label="Parts completed" value={t.parts_completed} />
        <Tile icon="quiz" tone="violet" label={t.quiz_pass_rate === null ? 'Quiz attempts' : `Quiz attempts · ${t.quiz_pass_rate}% passed`} value={t.quiz_attempts} />
        <Tile icon="heart" tone="red" label="Helpful hearts" value={t.likes} />
      </section>
      {since && <p className="muted small">Own visit statistics began on {since.toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })}; earlier days show zero visitors. Completions, quiz attempts and hearts come from the learning records and go back further.</p>}
      {!since && <p className="note small">No visits have been recorded yet. Visit numbers start filling in once this release is live.</p>}

      <div className="two-col block">
        <section className="panel">
          <h2>Sign-ups per day</h2>
          <SignupChart data={data.signups_per_day} />
        </section>
        <section className="panel">
          <h2>By source tag</h2>
          <p className="muted small">The ?src= tag of the link people came from (for example ?src=whatsapp). Links without a tag are "(none)".</p>
          {data.by_source.length === 0 ? <p className="muted small">Nothing yet.</p> : (
            <div className="table-wrap">
              <table className="tbl">
                <thead><tr><th>Source</th><th>Visits</th><th>Sign-ups</th><th>Completions</th></tr></thead>
                <tbody>
                  {data.by_source.map((r) => <tr key={r.source}><td><code>{r.source}</code></td><td>{r.visits}</td><td>{r.signups}</td><td>{r.completions}</td></tr>)}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>

      <div className="two-col block">
        <section className="panel">
          <h2>Top 10 parts by views</h2>
          <PartTable rows={data.top_viewed} columns="views" empty="No part views yet." />
        </section>
        <section className="panel">
          <h2>Top 10 by completion rate</h2>
          <p className="muted small">Parts with at least 3 views in this period.</p>
          <PartTable rows={data.top_completion} columns="rate" empty="Not enough views yet." />
        </section>
      </div>
      <section className="panel block">
        <h2>Lowest 10 by "Helpful" ratio</h2>
        <p className="muted small">Hearts per 100 views, parts with at least 3 views. Low numbers point at parts worth a second look.</p>
        <PartTable rows={data.lowest_helpful} columns="helpful" empty="Not enough views yet." />
      </section>
    </>
  )
}

function YouTubeBlock() {
  const qc = useQueryClient()
  const { data, isLoading, isError } = useQuery({ queryKey: ['admin', 'growth', 'youtube'], queryFn: growth.youtube })
  const refreshing = !!data?.refreshing
  // The server refreshes an old cache in the background; look again shortly.
  useEffect(() => {
    if (!refreshing) return
    const t = window.setTimeout(() => qc.invalidateQueries({ queryKey: ['admin', 'growth', 'youtube'] }), 6000)
    return () => window.clearTimeout(t)
  }, [refreshing, qc])

  return (
    <section className="panel block" aria-labelledby="yt-h">
      <h2 id="yt-h">YouTube</h2>
      {isLoading ? <Loading /> : isError || !data ? <p className="error" role="alert">Could not load the YouTube numbers.</p> : <YouTubeBody d={data} />}
    </section>
  )
}

function YouTubeBody({ d }: { d: GrowthYouTube }) {
  if (!d.configured) {
    return (
      <div className="note small">
        <strong>Not configured.</strong> Set <code>YOUTUBE_API_KEY</code> on the server (a public YouTube Data API key; no sign-in needed) and
        restart the backend. Subscribers, views, likes and comments per video then appear here.
      </div>
    )
  }
  return (
    <>
      <section className="stats" aria-label="Channel">
        <Tile icon="youtube" tone="red" label="Subscribers" value={d.channel?.subscribers == null ? 'Hidden' : d.channel.subscribers} />
        <Tile icon="eye" tone="navy" label="Channel views (all videos)" value={d.channel?.views ?? 0} />
        <Tile icon="play" tone="orange" label="Views on course videos" value={d.total_views} />
      </section>
      <p className="muted small">
        {d.fetched_at ? `Public numbers from YouTube, fetched ${new Date(d.fetched_at).toLocaleString()}.` : 'No numbers fetched yet.'}
        {d.refreshing && ' Refreshing now…'} Refreshed at most once every 12 hours.
      </p>
      {d.videos.length > 0 && (
        <div className="table-wrap">
          <table className="tbl">
            <thead><tr><th>Video</th><th>Views</th><th>Likes</th><th>Comments</th></tr></thead>
            <tbody>
              {d.videos.map((v) => (
                <tr key={v.youtube_id}>
                  <td><a href={`https://www.youtube.com/watch?v=${v.youtube_id}`} target="_blank" rel="noreferrer noopener">{v.title}</a><br /><small className="muted">{v.course_title.split(':')[0]}</small></td>
                  <td>{nf.format(v.views)}</td><td>{nf.format(v.likes)}</td><td>{nf.format(v.comments)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <YouTubeAnalyticsSlot connected={d.analytics_connected} />
    </>
  )
}

/** Room for the later "YouTube Analytics" panel (watch time, traffic sources). It needs the owner to sign in with Google. */
function YouTubeAnalyticsSlot({ connected }: { connected: boolean }) {
  if (connected) return null
  return <p className="muted small analytics-slot">Watch time and traffic sources (YouTube Analytics) will appear here once the channel is connected. That needs a one-time sign-in by the owner.</p>
}

export function AdminGrowth() {
  const { user } = useAuth()
  usePageMeta('Growth')
  const [days, setDays] = useState<number>(30)
  if (user && user.role === 'instructor') {
    return (
      <Gate>
        <div className="empty"><Icon name="lock" size={28} /><h3>Owner access required</h3><p>The Growth dashboard is only for the site owner.</p></div>
      </Gate>
    )
  }
  return (
    <Gate>
      <PageHeader title="Growth" subtitle="Who visits, who signs up and what they watch. Counted by this site itself: no cookies, no third parties." />
      <div className="period" role="group" aria-label="Period">
        {PERIODS.map((p) => (
          <button key={p} type="button" className={`btn small${days === p ? '' : ' ghost'}`} aria-pressed={days === p} onClick={() => setDays(p)}>
            Last {p} days
          </button>
        ))}
      </div>
      <Platform days={days} />
      <YouTubeBlock />
    </Gate>
  )
}
