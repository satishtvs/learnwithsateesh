import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { growth, type Growth, type GrowthAnalytics, type GrowthPartRow, type GrowthYouTube } from './api'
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
    </>
  )
}

/** Plain SVG bars for one number per day. */
function DayBars({ data, label, unit }: { data: { date: string; value: number }[]; label: string; unit: string }) {
  const W = 600
  const H = 130
  const PAD = { l: 34, r: 6, t: 8, b: 20 }
  const max = Math.max(1, ...data.map((d) => d.value))
  const bw = (W - PAD.l - PAD.r) / Math.max(1, data.length)
  const y = (v: number) => PAD.t + (H - PAD.t - PAD.b) * (1 - v / max)
  const every = Math.ceil(data.length / 6)
  const total = data.reduce((a, d) => a + d.value, 0)
  return (
    <figure className="chart">
      <figcaption className="small"><strong>{label}</strong> <span className="muted">· {nf.format(Math.round(total))} {unit} in total</span></figcaption>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${label} per day, ${Math.round(total)} ${unit} in total`} className="chart-svg">
        {[0, max / 2, max].map((v) => (
          <g key={v}>
            <line x1={PAD.l} x2={W - PAD.r} y1={y(v)} y2={y(v)} className="chart-grid" />
            <text x={PAD.l - 4} y={y(v) + 4} textAnchor="end" className="chart-axis">{nf.format(Math.round(v))}</text>
          </g>
        ))}
        {data.map((d, i) => {
          const h = (H - PAD.t - PAD.b) * (d.value / max)
          return (
            <g key={d.date}>
              <rect x={PAD.l + i * bw + bw * 0.15} y={H - PAD.b - h} width={Math.max(1, bw * 0.7)} height={h} rx={2} className="chart-bar">
                <title>{`${d.date}: ${nf.format(Math.round(d.value))} ${unit}`}</title>
              </rect>
              {i % every === 0 && <text x={PAD.l + i * bw + bw / 2} y={H - 5} textAnchor="middle" className="chart-axis">{d.date.slice(5)}</text>}
            </g>
          )
        })}
      </svg>
    </figure>
  )
}

const dur = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`

/** Share bars for a name/number list (traffic sources, devices). */
function ShareList({ rows, empty }: { rows: { name: string; views: number }[]; empty: string }) {
  if (!rows.length) return <p className="muted small">{empty}</p>
  const total = rows.reduce((a, r) => a + r.views, 0) || 1
  return (
    <ul className="shares">
      {rows.map((r) => (
        <li key={r.name}>
          <span className="share-name">{r.name}</span>
          <span className="share-bar" aria-hidden="true"><span style={{ width: `${Math.max(2, Math.round((100 * r.views) / total))}%` }} /></span>
          <span className="share-val">{nf.format(r.views)} <small className="muted">({Math.round((100 * r.views) / total)}%)</small></span>
        </li>
      ))}
    </ul>
  )
}

function Unavail({ what }: { what: string }) {
  return <p className="muted small">{what} is not available for this channel or period.</p>
}

/** YouTube Analytics (owner OAuth, cached on the server): watch time, retention, traffic sources, devices. */
function AnalyticsPanel({ days }: { days: number }) {
  const qc = useQueryClient()
  const { data, isLoading, isError } = useQuery({ queryKey: ['admin', 'growth', 'analytics', days], queryFn: () => growth.analytics(days) })
  const waiting = !!data && data.configured && (data.refreshing || data.state === 'loading')
  useEffect(() => {
    if (!waiting) return
    const t = window.setTimeout(() => qc.invalidateQueries({ queryKey: ['admin', 'growth', 'analytics', days] }), 5000)
    return () => window.clearTimeout(t)
  }, [waiting, data?.fetched_at, qc, days])

  return (
    <section className="panel block" aria-labelledby="yta-h">
      <h2 id="yta-h">YouTube Analytics</h2>
      {isLoading ? <Loading /> : isError || !data ? <p className="error" role="alert">Could not load YouTube Analytics.</p> : <AnalyticsBody d={data} days={days} />}
    </section>
  )
}

function AnalyticsBody({ d, days }: { d: GrowthAnalytics; days: number }) {
  if (!d.configured || d.state === 'not_configured') {
    return (
      <div className="note small">
        <strong>Not connected.</strong> Watch time, traffic sources and retention need the owner's one-time Google sign-in. Set <code>YT_ANALYTICS_CLIENT_ID</code>,{' '}
        <code>YT_ANALYTICS_CLIENT_SECRET</code> and <code>YT_ANALYTICS_REFRESH_TOKEN</code> on the server (see deploy/README.md) and restart the backend.
      </div>
    )
  }
  if (d.state === 'reconnect') {
    return (
      <div className="note small" role="alert">
        <strong>Reconnect needed.</strong> Google no longer accepts the saved sign-in (it was revoked or expired). Sign in again with the pipeline's{' '}
        <code>python -m lws.yt_analytics_auth auth</code> and <code>finish</code>, then copy the three new values into the server <code>.env</code> and restart.
      </div>
    )
  }
  if (d.state === 'loading') return <p className="muted" role="status">Loading from YouTube… this can take a few seconds the first time.</p>
  if (d.state === 'error' && !d.totals && !d.sources) return <p className="error small" role="alert">YouTube Analytics is unavailable right now. {d.message}</p>
  const t = d.totals
  const daily = d.daily ?? []
  return (
    <>
      <p className="muted small">
        Last {days} days{d.end_date ? ` to ${d.end_date}` : ''}. YouTube Analytics runs about 2 to 3 days behind, so the newest days look low.
        {d.fetched_at && ` Fetched ${new Date(d.fetched_at).toLocaleString()}.`}{d.refreshing && ' Refreshing…'}
        {d.state === 'error' && d.message && <span className="error"> Last refresh failed: {d.message}</span>}
      </p>
      {t ? (
        <section className="stats" aria-label="YouTube totals">
          <Tile icon="eye" tone="navy" label="Views" value={t.views} />
          <Tile icon="clock" tone="orange" label="Watch time (hours)" value={t.watch_hours} />
          <Tile icon="play" tone="violet" label="Average view duration" value={dur(t.avg_view_seconds)} />
          <Tile icon="chart" tone="green" label="Average percentage viewed" value={`${t.avg_view_percent}%`} />
          <Tile icon="youtube" tone="red" label={`Subscribers (${t.subs_gained} gained, ${t.subs_lost} lost)`} value={`${t.subs_gained - t.subs_lost >= 0 ? '+' : ''}${t.subs_gained - t.subs_lost}`} />
          <Tile icon="heart" tone="red" label="Likes" value={t.likes} />
        </section>
      ) : <Unavail what="Channel totals" />}

      <div className="two-col block">
        <div>
          {daily.length ? <DayBars data={daily.map((x) => ({ date: x.date, value: x.views }))} label="Views per day" unit="views" /> : <Unavail what="Views per day" />}
        </div>
        <div>
          {daily.length ? <DayBars data={daily.map((x) => ({ date: x.date, value: x.watch_minutes / 60 }))} label="Watch time per day" unit="hours" /> : <Unavail what="Watch time per day" />}
        </div>
      </div>

      <div className="two-col block">
        <section>
          <h3>Traffic sources</h3>
          {d.sources ? <ShareList rows={d.sources} empty="No views in this period." /> : <Unavail what="Traffic sources" />}
        </section>
        <section>
          <h3>Top external websites</h3>
          {d.referrers ? <ShareList rows={d.referrers} empty="None." /> : <p className="muted small">No external referrers reported for this period.</p>}
          {d.devices && (<><h3 className="subhead">Devices</h3><ShareList rows={d.devices} empty="None." /></>)}
        </section>
      </div>

      <h3 className="subhead">Top 15 videos by views</h3>
      {d.videos ? (
        <div className="table-wrap">
          <table className="tbl">
            <thead><tr><th>Video</th><th>Views</th><th title="Average view duration">Avg. time</th><th title="Average percentage viewed">Avg. %</th></tr></thead>
            <tbody>
              {d.videos.map((v) => (
                <tr key={v.youtube_id}>
                  <td>
                    {v.title && v.course_slug ? <Link to={`/courses/${v.course_slug}/parts/${v.part_slug}`}>{v.title}</Link> : <a href={`https://www.youtube.com/watch?v=${v.youtube_id}`} target="_blank" rel="noreferrer noopener">{v.youtube_id}</a>}
                    {v.course_title && <><br /><small className="muted">{v.course_title.split(':')[0]}</small></>}
                  </td>
                  <td>{nf.format(v.views)}</td><td>{dur(v.avg_view_seconds)}</td><td>{v.avg_view_percent}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : <Unavail what="Per-video numbers" />}

      {d.demographics && d.demographics.length > 0 && (
        <>
          <h3 className="subhead">Viewer age and gender</h3>
          <div className="table-wrap">
            <table className="tbl">
              <thead><tr><th>Age</th><th>Gender</th><th>Share of viewers</th></tr></thead>
              <tbody>{d.demographics.map((x) => <tr key={`${x.age}-${x.gender}`}><td>{x.age}</td><td>{x.gender}</td><td>{x.percent}%</td></tr>)}</tbody>
            </table>
          </div>
        </>
      )}
    </>
  )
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
      <AnalyticsPanel days={days} />
    </Gate>
  )
}
