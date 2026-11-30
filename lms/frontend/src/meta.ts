import { useEffect } from 'react'

export const SITE_NAME = 'Learn With Sateesh'
export const DEFAULT_TITLE = 'Learn With Sateesh | AI & ML for B.Tech students'
export const DEFAULT_DESCRIPTION =
  'Clear, syllabus-aligned video parts on AI and Machine Learning for B.Tech students, by Sateesh Kumar Talupuri.'

function setMeta(selector: string, attr: string, key: string, content: string) {
  let el = document.head.querySelector<HTMLMetaElement>(selector)
  if (!el) {
    el = document.createElement('meta')
    el.setAttribute(attr, key)
    document.head.appendChild(el)
  }
  el.content = content
}

/**
 * Sets the browser tab title and the meta description for the current page, and puts the defaults back when the
 * page goes away. (WhatsApp, Telegram and Google do not run this: they read the server-rendered /share/ pages.)
 */
export function usePageMeta(title: string | null | undefined, description?: string | null) {
  useEffect(() => {
    if (!title) return
    const full = title.includes(SITE_NAME) ? title : `${title} | ${SITE_NAME}`
    const desc = description || DEFAULT_DESCRIPTION
    document.title = full
    setMeta('meta[name="description"]', 'name', 'description', desc)
    setMeta('meta[property="og:title"]', 'property', 'og:title', full)
    setMeta('meta[property="og:description"]', 'property', 'og:description', desc)
    return () => {
      document.title = DEFAULT_TITLE
      setMeta('meta[name="description"]', 'name', 'description', DEFAULT_DESCRIPTION)
      setMeta('meta[property="og:title"]', 'property', 'og:title', DEFAULT_TITLE)
      setMeta('meta[property="og:description"]', 'property', 'og:description', DEFAULT_DESCRIPTION)
    }
  }, [title, description])
}
