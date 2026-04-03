import type { ToolCall } from '../types'

interface KnowledgeSourceItem {
  document_id?: string
  document_title?: string
  knowledge_scope?: string
  chunk_index?: number
  score?: number
  embedding_provider?: string
  embedding_model?: string
}

interface KnowledgeEvidenceItem {
  toolCallId: string
  query: string
  roleProfile: string
  embeddingProvider: string
  embeddingModel: string
  content: string
  sources: KnowledgeSourceItem[]
}

function asSourceItem(value: unknown): KnowledgeSourceItem | null {
  if (typeof value !== 'object' || value === null) return null
  const item = value as Record<string, unknown>
  return {
    document_id: typeof item.document_id === 'string' ? item.document_id : undefined,
    document_title: typeof item.document_title === 'string' ? item.document_title : undefined,
    knowledge_scope: typeof item.knowledge_scope === 'string' ? item.knowledge_scope : undefined,
    chunk_index: typeof item.chunk_index === 'number' ? item.chunk_index : undefined,
    score: typeof item.score === 'number' ? item.score : undefined,
    embedding_provider: typeof item.embedding_provider === 'string'
      ? item.embedding_provider
      : undefined,
    embedding_model: typeof item.embedding_model === 'string'
      ? item.embedding_model
      : undefined,
  }
}

export function extractKnowledgeEvidence(toolCalls: ToolCall[]): KnowledgeEvidenceItem[] {
  return toolCalls
    .filter(toolCall => toolCall.tool_name === 'retrieve_docs' && toolCall.output)
    .map(toolCall => {
      const query = typeof toolCall.input?.query === 'string' ? toolCall.input.query : ''
      const roleProfile = typeof toolCall.output?.role_profile === 'string'
        ? toolCall.output.role_profile
        : ''
      const embeddingProvider = typeof toolCall.output?.embedding_provider === 'string'
        ? toolCall.output.embedding_provider
        : ''
      const embeddingModel = typeof toolCall.output?.embedding_model === 'string'
        ? toolCall.output.embedding_model
        : ''
      const content = typeof toolCall.output?.content === 'string'
        ? toolCall.output.content
        : ''
      const rawSources = Array.isArray(toolCall.output?.sources)
        ? toolCall.output.sources
        : []
      const sources = rawSources
        .map(asSourceItem)
        .filter((source): source is KnowledgeSourceItem => !!source && !!source.document_title)

      return {
        toolCallId: toolCall.id,
        query,
        roleProfile,
        embeddingProvider,
        embeddingModel,
        content,
        sources,
      }
    })
}

export default function KnowledgeEvidence({ toolCalls }: { toolCalls: ToolCall[] }) {
  const evidenceItems = extractKnowledgeEvidence(toolCalls)

  if (evidenceItems.length === 0) {
    return null
  }

  return (
    <div className="bg-gray-900 rounded-lg border border-blue-900/60">
      <div className="p-4 border-b border-blue-900/40">
        <h2 className="text-white font-semibold text-sm">Knowledge Evidence</h2>
        <p className="text-xs text-gray-500 mt-1">
          Explicit proof of which Knowledge Docs chunks were retrieved through `retrieve_docs` in this run.
        </p>
      </div>
      <div className="divide-y divide-gray-800">
        {evidenceItems.map(item => (
          <div key={item.toolCallId} className="p-4 space-y-3">
            <div>
              <p className="text-xs text-blue-300 font-semibold uppercase tracking-wide">
                query
              </p>
              <p className="text-sm text-gray-100 mt-1">{item.query || '(empty query)'}</p>
              {item.roleProfile && (
                <p className="text-xs text-gray-600 mt-1">
                  role: {item.roleProfile.split('_').join(' ')}
                </p>
              )}
              {item.embeddingProvider && item.embeddingModel && (
                <p className="text-xs text-gray-600 mt-1">
                  embedding: {item.embeddingProvider} / {item.embeddingModel}
                </p>
              )}
            </div>

            {item.sources.length > 0 && (
              <div className="flex flex-wrap gap-2">
                {item.sources.map(source => (
                  <span
                    key={`${item.toolCallId}-${source.document_id}-${source.chunk_index}`}
                    className="px-2 py-1 rounded bg-blue-950/50 text-blue-200 text-xs"
                  >
                    {source.document_title}
                    {source.knowledge_scope ? ` · ${source.knowledge_scope}` : ''}
                    {typeof source.score === 'number' ? ` · score ${source.score.toFixed(4)}` : ''}
                    {source.embedding_provider && source.embedding_model
                      ? ` · ${source.embedding_provider}/${source.embedding_model}`
                      : ''}
                  </span>
                ))}
              </div>
            )}

            {item.content && (
              <pre className="bg-gray-950/60 rounded p-3 text-xs text-gray-300 whitespace-pre-wrap max-h-56 overflow-auto">
                {item.content}
              </pre>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}
