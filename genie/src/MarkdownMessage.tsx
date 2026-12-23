import { memo } from 'react'
import ReactMarkdown from 'react-markdown'
import rehypeSanitize from 'rehype-sanitize'
import remarkBreaks from 'remark-breaks'
import remarkGfm from 'remark-gfm'

const remarkPlugins = [remarkGfm, remarkBreaks]
const rehypePlugins = [rehypeSanitize]

function safeUrlTransform(value: string): string {
  try {
    const protocol = new URL(value, window.location.href).protocol
    return ['http:', 'https:', 'mailto:'].includes(protocol) ? value : ''
  } catch {
    return ''
  }
}

export const MarkdownMessage = memo(function MarkdownMessage({ children }: { children: string }) {
  return <div className="markdown-content"><ReactMarkdown remarkPlugins={remarkPlugins} rehypePlugins={rehypePlugins} urlTransform={safeUrlTransform} components={{
    a: ({ href, children: linkChildren }) => {
      const safeHref = href ? safeUrlTransform(href) : ''
      const external = safeHref.startsWith('https://') || safeHref.startsWith('http://')
      return safeHref ? <a href={safeHref} target={external ? '_blank' : undefined} rel={external ? 'noopener noreferrer nofollow' : undefined}>{linkChildren}</a> : <span>{linkChildren}</span>
    },
  }}>{children}</ReactMarkdown></div>
})
