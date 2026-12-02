import { useQuery } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { getPublicStats, listCourses, type CourseProgress, type CourseSummary } from './api'
import { isStaffUser, useAuth } from './auth'
import { CourseGrid } from './courses'
import { ChannelButtons, SubscribeButton } from './engage'
import { SEMESTERS, shortTitle } from './format'
import { useAllProgress, useCatalogue, useSemesterCourses, useSyllabus } from './state'
import { SyllabusForm } from './syllabus-form'
import { CourseTile, Icon, Loading, ProgressBar, type IconName } from './ui'

function useAllCourses() {
  return useQuery({ queryKey: ['courses', {}], queryFn: () => listCourses() })
}

const scrollToCourses = () =>
  document.getElementById('my-courses')?.scrollIntoView({ behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' })

function syllabusLine(labels: ReturnType<typeof useSyllabus>['labels']) {
  return [labels.universityShort, labels.regulation, labels.branchShort, labels.semester].filter(Boolean).join(' · ')
}

/** The first-run card: "Set up your syllabus". */
function SetupCard({ onSaved, submitLabel = 'Save' }: { onSaved?: () => void; submitLabel?: string }) {
  return (
    <section className="card setup-card" aria-labelledby="setup-h">
      <span className="eyebrow">Start here</span>
      <h2 id="setup-h">Set up your syllabus</h2>
      <p className="muted small">Tell us where you study and we show your semester's courses everywhere on the site.</p>
      <SyllabusForm submitLabel={submitLabel} onSaved={onSaved} compact />
    </section>
  )
}

/**
 * The one-step chooser on the visitor home page: "Which branch and semester are you in?". The university is JNTUH and the
 * regulation R22 (the syllabus the site covers today); the full five-field form is behind "More options".
 */
function QuickChooser({ onMore }: { onMore: () => void }) {
  const { save } = useSyllabus()
  const catalogue = useCatalogue()
  const navigate = useNavigate()
  const uni = catalogue.data?.universities[0] ?? null
  const regulation = uni?.regulations.find((r) => r.code === 'R22')?.code ?? uni?.regulations[uni.regulations.length - 1]?.code ?? null
  const [branch, setBranch] = useState('')
  const [sem, setSem] = useState('')
  const [state, setState] = useState<'idle' | 'saving' | 'error'>('idle')
  const [error, setError] = useState('')

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    if (!uni || !branch || !sem) {
      setState('error')
      setError('Choose your branch and semester.')
      return
    }
    const [year, semester] = sem.split('-').map(Number)
    setState('saving')
    try {
      await save({ university: uni.slug, regulation, branch, joined_year: null, year, semester })
      navigate('/courses') // the saved syllabus is the default filter there
    } catch {
      setState('error')
      setError('Could not save your choice. Please try again.')
    }
  }

  return (
    <section className="card setup-card chooser" aria-labelledby="choose-h">
      <h2 id="choose-h">Which branch and semester are you in?</h2>
      {catalogue.isLoading ? (
        <p className="muted">Loading…</p>
      ) : !uni ? (
        <p className="muted">Options could not be loaded. Please refresh the page.</p>
      ) : (
        <form onSubmit={onSubmit} className="chooser-form">
          <div className="chooser-fields">
            <label className="sel">
              <span>Branch</span>
              <select value={branch} onChange={(e) => { setBranch(e.target.value); setState('idle') }}>
                <option value="">Choose your branch</option>
                {uni.branches.map((b) => <option key={b.slug} value={b.slug}>{b.short_name}</option>)}
              </select>
            </label>
            <label className="sel">
              <span>Semester</span>
              <select value={sem} onChange={(e) => { setSem(e.target.value); setState('idle') }}>
                <option value="">Choose your semester</option>
                {SEMESTERS.map((s) => <option key={s.label} value={`${s.year}-${s.semester}`}>{s.label} (Year {s.year}, Sem {s.semester})</option>)}
              </select>
            </label>
          </div>
          {state === 'error' && <p className="error small" role="alert">{error}</p>}
          <button type="submit" className="btn" disabled={state === 'saving'}>{state === 'saving' ? 'Saving…' : 'Show my courses'}</button>
          <p className="muted small">
            {uni.short_name}{regulation ? ` ${regulation}` : ''} syllabus. Studying under another syllabus? <button type="button" className="link-btn" onClick={onMore}>More options</button>
          </p>
        </form>
      )}
    </section>
  )
}

/** Optional "students, videos watched, quizzes taken" strip; the server only enables it when the owner switches it on. */
function PublicCounters() {
  const { data } = useQuery({ queryKey: ['public-stats'], queryFn: getPublicStats, staleTime: 5 * 60_000, retry: false })
  if (!data?.enabled) return null
  const items: [number | null, string][] = [
    [data.students, 'students learning'],
    [data.videos_watched, 'videos watched'],
    [data.quizzes_taken, 'quizzes taken'],
  ]
  return (
    <ul className="counters" aria-label="Learning on the site so far">
      {items.map(([n, label]) => (
        <li key={label}><strong>{new Intl.NumberFormat('en-IN').format(n ?? 0)}</strong> {label}</li>
      ))}
    </ul>
  )
}

const STEPS: { icon: IconName; title: string; text: string }[] = [
  { icon: 'play', title: 'Watch', text: 'Short video parts that follow your syllabus, unit by unit.' },
  { icon: 'notes', title: 'Revise', text: 'Key points under every part, ready for the night before the exam.' },
  { icon: 'quiz', title: 'Check', text: 'Practice questions with an explanation for every answer.' },
]
const TRUST: { icon: IconName; text: string }[] = [
  { icon: 'sparkle', text: 'Free to watch' },
  { icon: 'captions', text: 'Captions on every video' },
  { icon: 'shield', text: 'No ads' },
]

function firstFreePart(lists: (CourseSummary[] | undefined)[]): { course: string; part: string } | null {
  for (const list of lists) {
    for (const c of list ?? []) if (c.previews[0]) return { course: c.slug, part: c.previews[0].slug }
  }
  return null
}

function SemesterSection({ title }: { title?: string }) {
  const { complete, labels, syllabus } = useSyllabus()
  const semester = useSemesterCourses()
  const all = useAllCourses()
  if (!complete) {
    return (
      <section className="block" id="my-courses">
        <div className="section-row">
          <h2 className="section-title">Courses</h2>
          <Link to="/courses" className="more">Browse all courses</Link>
        </div>
        <CourseGrid courses={all.data?.slice(0, 6)} loading={all.isLoading} />
      </section>
    )
  }
  return (
    <section className="block" id="my-courses">
      <div className="section-row">
        <div>
          <h2 className="section-title">{title ?? 'Your semester'}</h2>
          <p className="muted small">{syllabusLine(labels)}</p>
        </div>
        <Link to="/courses" className="more">Browse all courses</Link>
      </div>
      <CourseGrid
        courses={semester.data}
        loading={semester.isLoading}
        empty={
          <div className="empty">
            <Icon name="courses" size={28} />
            <h3>No courses for this semester yet</h3>
            <p>Courses for {syllabusLine(labels)} are on the way. Meanwhile, every published course is open to you.</p>
            <Link className="btn" to={`/courses?university=${syllabus.university}`}>Browse all courses</Link>
          </div>
        }
      />
    </section>
  )
}

function VisitorHome() {
  const { complete, labels, ready } = useSyllabus()
  const loc = useLocation()
  const askedToEdit = !!(loc.state as { editSyllabus?: boolean } | null)?.editSyllabus
  const [edit, setEdit] = useState(askedToEdit)
  const [moreOptions, setMoreOptions] = useState(false)
  const [seenKey, setSeenKey] = useState(loc.key)
  if (loc.key !== seenKey) {
    // "Change" in the Learn panel while already on Home
    setSeenKey(loc.key)
    if (askedToEdit) setEdit(true)
  }
  const semester = useSemesterCourses()
  const all = useAllCourses()
  const free = firstFreePart([semester.data, all.data])

  return (
    <>
      <section className="hero">
        <div className="hero-text">
          <span className="eyebrow">For B.Tech students · JNTUH</span>
          <h1>Learn your syllabus the <span>exam-ready</span> way</h1>
          <p>
            Short video parts that follow your syllabus unit by unit, with key points and quizzes. The first part of every
            course is free to watch, no account needed.
          </p>
          <div className="cta">
            <Link className="btn accent" to={free ? `/courses/${free.course}/parts/${free.part}` : '/courses'}>
              <Icon name="play" size={15} /> Watch free preview
            </Link>
            <Link className="btn ghost" to="/courses">Browse courses</Link>
          </div>
        </div>
        <div className="hero-side">
          {!ready ? (
            <Loading />
          ) : !complete || edit ? (
            moreOptions ? (
              <SetupCard submitLabel="Show my courses" onSaved={() => { setEdit(false); setMoreOptions(false); window.setTimeout(scrollToCourses, 50) }} />
            ) : (
              <QuickChooser onMore={() => setMoreOptions(true)} />
            )
          ) : (
            <section className="card setup-card" aria-labelledby="mine-h">
              <span className="eyebrow">My syllabus</span>
              <h2 id="mine-h">{[labels.regulation, labels.branchShort].filter(Boolean).join(' · ')}</h2>
              <p className="muted">{labels.universityShort} · {labels.semester}</p>
              <div className="cta">
                <button type="button" className="btn" onClick={scrollToCourses}>Show my courses</button>
                <button type="button" className="btn ghost" onClick={() => setEdit(true)}>Change</button>
              </div>
              <p className="muted small">Saved in this browser. Create a free account to keep it on every device.</p>
            </section>
          )}
        </div>
      </section>

      <PublicCounters />

      <ul className="trust" aria-label="Good to know">
        {TRUST.map((t) => <li key={t.text}><Icon name={t.icon} size={17} /> {t.text}</li>)}
      </ul>

      <SemesterSection title="Your semester's courses" />

      <section className="block">
        <h2 className="section-title">How it works</h2>
        <ol className="how">
          {STEPS.map((s, i) => (
            <li key={s.title} className="card">
              <span className="how-ico"><Icon name={s.icon} size={20} /></span>
              <h3><span className="how-no">{i + 1}.</span> {s.title}</h3>
              <p>{s.text}</p>
            </li>
          ))}
        </ol>
      </section>

      <section className="cta-band">
        <div>
          <h2>Keep your progress on every device</h2>
          <p>A free account saves your syllabus, the parts you have finished and your quiz scores.</p>
        </div>
        <div className="cta-actions">
          <Link className="btn accent" to="/register">Create a free account</Link>
          <SubscribeButton />
          <ChannelButtons />
        </div>
      </section>
    </>
  )
}

/**
 * Continue where you stopped: one row per course the student has started (any semester), most recently opened first,
 * each with its own progress and Resume button. Before anything is started: the first course of their semester.
 */
function ResumeCards() {
  const progress = useAllProgress()
  const semester = useSemesterCourses()
  if (progress.isLoading) return <Loading />
  const rows = progress.data ?? []
  const started = rows
    .filter((p) => p.started)
    .sort((a, b) => ((a.last_seen_at ?? '') < (b.last_seen_at ?? '') ? 1 : -1))
  if (!started.length) {
    const firstOfSemester = semester.data?.map((c) => rows.find((p) => p.course_slug === c.slug)).find((p) => p?.resume)
    return firstOfSemester ? <ResumeCard p={firstOfSemester} eyebrow="Start your semester" /> : null
  }
  return (
    <div className="resume-list">
      {started.map((p, i) => (
        <ResumeCard
          key={p.course_slug}
          p={p}
          compact={i > 0}
          eyebrow={i === 0 ? 'Continue where you stopped' : p.resume ? 'Also in progress' : 'Completed'}
        />
      ))}
    </div>
  )
}

function ResumeCard({ p, eyebrow, compact = false }: { p: CourseProgress; eyebrow: string; compact?: boolean }) {
  const started = p.started
  const hid = `resume-h-${p.course_slug}`
  return (
    <section className={`card resume-card${compact ? ' compact' : ''}`} aria-labelledby={hid}>
      <CourseTile title={p.course_title} size={compact ? 'md' : 'lg'} />
      <div className="rc-body">
        <span className="eyebrow">{eyebrow}</span>
        <h2 id={hid}>{shortTitle(p.course_title)}</h2>
        {p.resume ? <p className="rc-next">{started ? 'Next' : 'First'}: {p.resume.title}</p> : <p className="rc-next">You have completed every part.</p>}
        {started && (
          <div className="card-progress">
            <ProgressBar percent={p.percent} label={`${shortTitle(p.course_title)} progress`} />
            <span>{p.completed} of {p.total} parts · {p.percent}%</span>
          </div>
        )}
      </div>
      <div className="rc-action">
        {p.resume ? (
          <Link className="btn accent" to={`/courses/${p.course_slug}/parts/${p.resume.slug}`}><Icon name="play" size={15} /> {started ? 'Resume' : 'Start'}</Link>
        ) : (
          <Link className="btn ghost" to={`/courses/${p.course_slug}`}>Open the course</Link>
        )}
      </div>
    </section>
  )
}

/** Courses the student has started that are not part of the saved semester (e.g. studying a year ahead). */
function OtherCourses() {
  const { complete } = useSyllabus()
  const semester = useSemesterCourses()
  const all = useAllCourses()
  const progress = useAllProgress()
  if (!complete || !semester.data || !all.data || !progress.data) return null
  const inSemester = new Set(semester.data.map((c) => c.slug))
  const started = new Set(progress.data.filter((p) => p.started).map((p) => p.course_slug))
  const others = all.data.filter((c) => started.has(c.slug) && !inSemester.has(c.slug))
  if (!others.length) return null
  return (
    <section className="block" id="other-courses">
      <div className="section-row">
        <div>
          <h2 className="section-title">Other courses you're following</h2>
          <p className="muted small">From other semesters</p>
        </div>
      </div>
      <CourseGrid courses={others} loading={false} />
    </section>
  )
}

function StudentHome() {
  const { user } = useAuth()
  const { complete, ready } = useSyllabus()
  const first = (user?.full_name || '').trim().split(/\s+/)[0]
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Welcome back{first ? `, ${first}` : ''}</h1>
          <p className="sub">Pick up where you stopped in any of your courses, or open a course of your semester.</p>
        </div>
      </div>
      {ready && !complete && <SetupCard />}
      <ResumeCards />
      <SemesterSection />
      <OtherCourses />
    </>
  )
}

export function Home() {
  const { user } = useAuth()
  if (isStaffUser(user)) return <Navigate to="/admin" replace />
  return user ? <StudentHome /> : <VisitorHome />
}
