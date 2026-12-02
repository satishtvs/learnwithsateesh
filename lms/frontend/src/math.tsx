import { Fragment, useEffect, useState } from 'react'

/**
 * Text with inline TeX between dollar signs, e.g. "The normal equation $w = (X^\top X)^{-1} X^\top y$ ...".
 * KaTeX is loaded only when some text on the page has a formula, so pages without maths stay light.
 */
type Katex = typeof import('katex').default
let katex: Katex | null = null
let loading: Promise<void> | null = null
function loadKatex(): Promise<void> {
  loading ??= Promise.all([import('katex'), import('katex/dist/katex.min.css')]).then(([m]) => {
    katex = m.default
  })
  return loading
}

const PIECES = /(\$[^$\n]+\$)/g
export const hasMath = (text: string) => /\$[^$\n]+\$/.test(text)

export function MathText({ text }: { text: string }) {
  const need = hasMath(text)
  const [, setReady] = useState(!!katex)
  useEffect(() => {
    if (need && !katex) {
      let alive = true
      loadKatex().then(() => alive && setReady(true), () => {})
      return () => {
        alive = false
      }
    }
  }, [need])
  if (!need) return <>{text}</>
  return (
    <>
      {text.split(PIECES).map((piece, i) => {
        if (piece.length > 2 && piece.startsWith('$') && piece.endsWith('$')) {
          const tex = piece.slice(1, -1)
          if (!katex) return <span key={i} className="math-pending">{tex}</span>
          try {
            const html = katex.renderToString(tex, { throwOnError: true, output: 'htmlAndMathml' })
            return <span key={i} className="math" dangerouslySetInnerHTML={{ __html: html }} />
          } catch {
            return <code key={i}>{tex}</code>
          }
        }
        return <Fragment key={i}>{piece}</Fragment>
      })}
    </>
  )
}
