import type { ReactNode } from 'react'

function renderInlineMarkdown(text: string): string {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/\*\*(.+?)\*\*/g, '<strong class="text-white font-semibold">$1</strong>')
    .replace(/`([^`]+?)`/g, '<code class="px-1 py-0.5 rounded bg-gray-900 text-blue-200 text-[0.8em]">$1</code>')
}

export default function MarkdownRenderer({ content }: { content: string }) {
  const lines = content.split('\n')
  const nodes: ReactNode[] = []
  let listItems: string[] = []

  const flushList = () => {
    if (listItems.length === 0) return
    nodes.push(
      <ul key={`list-${nodes.length}`} className="list-disc pl-5 space-y-1">
        {listItems.map((item, index) => (
          <li
            key={`${index}-${item}`}
            className="text-sm text-gray-200 leading-relaxed"
            dangerouslySetInnerHTML={{ __html: renderInlineMarkdown(item) }}
          />
        ))}
      </ul>,
    )
    listItems = []
  }

  lines.forEach((rawLine, index) => {
    const trimmed = rawLine.trim()

    if (!trimmed) {
      flushList()
      return
    }

    const headingMatch = trimmed.match(/^(#{1,3})\s+(.+)$/)
    if (headingMatch) {
      flushList()
      const level = headingMatch[1].length
      const headingClass = level === 1
        ? 'text-base font-semibold text-white mt-4'
        : level === 2
          ? 'text-sm font-semibold text-white mt-4'
          : 'text-sm font-semibold text-blue-200 mt-3'
      nodes.push(
        <p
          key={`heading-${index}`}
          className={headingClass}
          dangerouslySetInnerHTML={{ __html: renderInlineMarkdown(headingMatch[2]) }}
        />,
      )
      return
    }

    const bulletMatch = trimmed.match(/^[-*]\s+(.+)$/)
    if (bulletMatch) {
      listItems.push(bulletMatch[1])
      return
    }

    flushList()
    nodes.push(
      <p
        key={`line-${index}`}
        className="text-sm text-gray-200 leading-relaxed"
        dangerouslySetInnerHTML={{ __html: renderInlineMarkdown(trimmed) }}
      />,
    )
  })

  flushList()

  return <div className="space-y-2">{nodes}</div>
}
