import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { ApiError, getQuiz, listAllQuizzes, submitAttempt, type AttemptResult, type QuizDetail } from './api'
import { isStaffUser, useAuth } from './auth'
import { LoginGate, QuizStatus } from './courses'
import { MathText } from './math'
import { usePageMeta } from './meta'
import { Icon, PageHeader } from './ui'

const LETTERS = 'ABCDEF'

export function QuizzesPage() {
  const { user } = useAuth()
  const { data, isLoading } = useQuery({ queryKey: ['quizzes', 'all', user?.id ?? 'anon'], queryFn: listAllQuizzes })
  const byCourse = new Map<string, { title: string; items: NonNullable<typeof data> }>()
  for (const q of data ?? []) {
    const g = byCourse.get(q.course_slug) ?? { title: q.course_title, items: [] }
    g.items.push(q)
    byCourse.set(q.course_slug, g)
  }
  return (
    <>
      <PageHeader title="Quizzes" subtitle="Check what you have learnt. Retake any quiz as often as you like; your best score counts." />
      {isLoading ? (
        <p className="muted">Loading…</p>
      ) : byCourse.size === 0 ? (
        <div className="empty">
          <Icon name="quiz" size={28} />
          <h3>Quizzes are on the way</h3>
          <p>Practice quizzes for each unit are being prepared. They will appear here as soon as they are ready.</p>
          <Link className="btn" to="/courses">Browse courses</Link>
        </div>
      ) : (
        [...byCourse.entries()].map(([slug, g]) => (
          <section key={slug} className="panel">
            <h2><Link to={`/courses/${slug}`}>{g.title}</Link></h2>
            <ul className="rows">
              {g.items.map((q) => (
                <li key={q.slug}>
                  <Link to={`/courses/${slug}/quizzes/${q.slug}`} className="row quiz">
                    <span className="ico quiz"><Icon name="quiz" size={15} /></span>
                    <span className="t">
                      {q.title}
                      <small>{q.question_count} questions · pass mark {q.pass_percent}%</small>
                    </span>
                    <QuizStatus q={q} />
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        ))
      )}
    </>
  )
}

function Result({
  quiz,
  result,
  course,
  embedded = false,
  onRetake,
}: {
  quiz: QuizDetail
  result: AttemptResult
  course: string
  embedded?: boolean
  onRetake: () => void
}) {
  const byId = new Map(result.results.map((r) => [r.question_id, r]))
  return (
    <>
      <section className={`score-card ${result.passed ? 'pass' : 'fail'}`} aria-live="polite">
        <div className="score-ring" style={{ ['--p' as string]: `${result.percent}%` }}>
          <span>{result.percent}%</span>
        </div>
        <div>
          <h2>{result.passed ? 'Well done, you passed!' : 'Not there yet. Keep going!'}</h2>
          <p>
            You got <strong>{result.score}</strong> of <strong>{result.total}</strong> right. Pass mark: {result.pass_percent}%.
            {!result.passed && ' Read the explanations below, rewatch the part and try again.'}
          </p>
          <div className="cta">
            <button type="button" className="btn" onClick={onRetake}>Retake quiz</button>
            {!embedded && <Link className="btn ghost" to={`/courses/${course}`}>Back to course</Link>}
          </div>
        </div>
      </section>

      <h2 className="section-title">Review your answers</h2>
      {quiz.questions.map((q, i) => {
        const r = byId.get(q.id)!
        return (
          <section key={q.id} className={`q-card ${r.correct ? 'right' : 'wrong'}`}>
            <p className="q-text"><span className="q-num">{i + 1}</span><MathText text={q.prompt} /></p>
            <ul className="opts">
              {q.options.map((o, oi) => {
                const isCorrect = oi === r.correct_index
                const isChosen = oi === r.chosen
                return (
                  <li key={oi} className={`opt review${isCorrect ? ' is-correct' : ''}${isChosen && !isCorrect ? ' is-wrong' : ''}`}>
                    <span className="letter">{LETTERS[oi]}</span>
                    <span><MathText text={o} /></span>
                    {isCorrect && <span className="tag">Correct answer</span>}
                    {isChosen && !isCorrect && <span className="tag">Your answer</span>}
                  </li>
                )
              })}
            </ul>
            {r.chosen === null && <p className="note small">You skipped this question.</p>}
            {r.explanation && <p className="explain"><strong>Why: </strong><MathText text={r.explanation} /></p>}
          </section>
        )
      })}
    </>
  )
}

export function QuizPage() {
  const { slug = '', quizSlug = '' } = useParams()
  const { user, loading } = useAuth()
  const { data } = useQuery({
    queryKey: ['quiz', slug, quizSlug, user?.id ?? 'anon'],
    queryFn: () => getQuiz(slug, quizSlug),
    enabled: !loading,
    retry: false,
  })
  usePageMeta(data ? `Quiz: ${data.title}` : null, data ? `Practice quiz: ${data.title}. Check yourself with an explanation for every answer.` : null)
  return (
    <>
      <nav className="crumbs" aria-label="Breadcrumb">
        <Link to="/courses">Courses</Link><Icon name="chevron" size={14} />
        <Link to={`/courses/${slug}`}>Course</Link>
        {data?.unit_code && <><Icon name="chevron" size={14} /><span>{data.unit_code} · {data.unit_title}</span></>}
      </nav>
      {data && (
        <PageHeader title={data.title}>
          <QuizStatus q={data} />
        </PageHeader>
      )}
      <QuizRunner slug={slug} quizSlug={quizSlug} />
    </>
  )
}

/** The questions, submit button and result. Used on the quiz page and inline under a part's video. */
export function QuizRunner({
  slug,
  quizSlug,
  embedded = false,
  onPassed,
}: {
  slug: string
  quizSlug: string
  embedded?: boolean
  onPassed?: () => void
}) {
  const { user, loading } = useAuth()
  const staff = isStaffUser(user)
  const loc = useLocation()
  const qc = useQueryClient()
  const [answers, setAnswers] = useState<Record<number, number>>({})
  const [result, setResult] = useState<AttemptResult | null>(null)
  const [practise, setPractise] = useState(false) // a passed quiz stays folded away until the learner asks for it

  const { data, error, isLoading } = useQuery({
    queryKey: ['quiz', slug, quizSlug, user?.id ?? 'anon'],
    queryFn: () => getQuiz(slug, quizSlug),
    enabled: !loading,
    retry: false,
  })
  const submit = useMutation({
    mutationFn: () => {
      const all: Record<number, number | null> = {}
      for (const q of data!.questions) all[q.id] = answers[q.id] ?? null
      return submitAttempt(slug, quizSlug, all)
    },
    onSuccess: (r) => {
      setResult(r)
      if (!embedded) window.scrollTo({ top: 0, behavior: 'smooth' })
      if (r.passed) onPassed?.()
      qc.invalidateQueries({ queryKey: ['quizzes'] })
      qc.invalidateQueries({ queryKey: ['quiz', slug, quizSlug] })
      qc.invalidateQueries({ queryKey: ['my-attempts'] })
    },
  })

  if (loading || isLoading) return <p className="muted">Loading…</p>
  if (error instanceof ApiError && error.status === 401) {
    return (
      <LoginGate back={loc.pathname} title="Sign in to take this quiz" text="Quizzes are free; you just need a free account so we can save your scores." />
    )
  }
  if (error || !data) {
    if (embedded) return <p className="muted">Could not load the quiz.</p>
    return (
      <div className="empty">
        <h3>{error instanceof ApiError && error.status === 404 ? 'Quiz not found' : 'Could not load this quiz'}</h3>
        <Link className="btn" to="/courses">Back to courses</Link>
      </div>
    )
  }

  const total = data.questions.length
  const answered = data.questions.filter((q) => answers[q.id] !== undefined).length

  const retake = () => {
    setAnswers({})
    setResult(null)
    setPractise(true)
    if (!embedded) window.scrollTo({ top: 0 })
  }

  if (data.passed && !result && !practise) {
    return (
      <section className="score-card pass passed-card" aria-label="Quiz passed">
        <div className="score-ring" style={{ ['--p' as string]: `${data.best_percent ?? 100}%` }}>
          <span>{data.best_percent ?? 100}%</span>
        </div>
        <div>
          <h2><Icon name="check" size={18} /> Quiz passed</h2>
          <p>
            Your best score is <strong>{data.best_percent ?? 100}%</strong> (pass mark {data.pass_percent}%). You can take
            it again any time to practise; your best score is kept.
          </p>
          <div className="cta">
            <button type="button" className="btn ghost" onClick={() => setPractise(true)}>Take the quiz again</button>
            {!embedded && <Link className="btn ghost" to={`/courses/${slug}`}>Back to course</Link>}
          </div>
        </div>
      </section>
    )
  }

  return (
    <>
      {data.passed && !result && (
        <p className="note small">
          You have already passed this quiz (best score {data.best_percent ?? 100}%). This try is for practice.{' '}
          <button type="button" className="link-btn" onClick={() => setPractise(false)}>Hide the quiz</button>
        </p>
      )}
      {result ? (
        <Result quiz={data} result={result} course={slug} embedded={embedded} onRetake={retake} />
      ) : (
        <form
          onSubmit={(e) => {
            e.preventDefault()
            submit.mutate()
          }}
        >
          <p className="note">
            {total} questions · pass mark {data.pass_percent}%. Choose one answer for each question. You see the correct
            answers and explanations after you submit.
          </p>
          {data.questions.map((q, i) => (
            <fieldset key={q.id} className="q-card">
              <legend className="q-text"><span className="q-num">{i + 1}</span><MathText text={q.prompt} /></legend>
              <div className="opts">
                {q.options.map((o, oi) => (
                  <label key={oi} className={`opt${answers[q.id] === oi ? ' selected' : ''}`}>
                    <input
                      type="radio"
                      name={`q${q.id}`}
                      checked={answers[q.id] === oi}
                      onChange={() => setAnswers((a) => ({ ...a, [q.id]: oi }))}
                    />
                    <span className="letter">{LETTERS[oi]}</span>
                    <span><MathText text={o} /></span>
                  </label>
                ))}
              </div>
            </fieldset>
          ))}
          <div className="submit-bar">
            {staff && <span className="muted small">Instructor preview: answers are not recorded.</span>}
            <span>{answered} of {total} answered{answered < total && ' · unanswered questions count as wrong'}</span>
            {submit.isError && <span role="alert" className="error">Could not submit. Try again.</span>}
            <button type="submit" className="btn" disabled={staff || submit.isPending || answered === 0} title={staff ? "Instructor preview: answers are not recorded" : undefined}>
              {submit.isPending ? 'Submitting…' : 'Submit answers'}
            </button>
          </div>
        </form>
      )}
    </>
  )
}
