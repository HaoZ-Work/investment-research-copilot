import { useEffect, useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  createKnowledgeDocument,
  deleteKnowledgeDocument,
  listKnowledgeDocuments,
  publishKnowledgeDocument,
  reindexKnowledgeDocuments,
  searchKnowledge,
  updateKnowledgeDocument,
} from '../api/client'
import { Trash2 } from 'lucide-react'
import MarkdownRenderer from '../components/MarkdownRenderer'
import type { KnowledgeSearchHit, RoleProfile } from '../types'

const ROLE_OPTIONS: Array<{ value: RoleProfile; label: string }> = [
  { value: 'financial_researcher', label: 'Financial Researcher' },
  { value: 'financial_data_engineer', label: 'Financial Data Engineer' },
]

const KNOWLEDGE_SCOPES = [
  'research_methodology',
  'market_metrics',
  'report_templates',
  'data_dictionary',
  'data_quality_runbook',
]

const EMPTY_DRAFT = {
  title: '',
  content_md: '',
  role_profile: 'financial_researcher' as RoleProfile,
  knowledge_scope: 'research_methodology',
  tagsText: '',
  status: 'draft' as 'draft' | 'published',
}

export default function KnowledgeDocs() {
  const qc = useQueryClient()
  const [roleFilter, setRoleFilter] = useState<RoleProfile>('financial_researcher')
  const [scopeFilter, setScopeFilter] = useState<string>('')
  const [selectedDocId, setSelectedDocId] = useState<string | null>(null)
  const [draft, setDraft] = useState(EMPTY_DRAFT)
  const [searchQuery, setSearchQuery] = useState('How should I structure a return comparison memo?')
  const [searchScope, setSearchScope] = useState<string>('')
  const [searchHits, setSearchHits] = useState<KnowledgeSearchHit[]>([])
  const [searchEmbeddingLabel, setSearchEmbeddingLabel] = useState('')

  const { data: documents = [] } = useQuery({
    queryKey: ['knowledge-documents', roleFilter, scopeFilter],
    queryFn: () => listKnowledgeDocuments({
      role_profile: roleFilter,
      knowledge_scope: scopeFilter || undefined,
    }),
  })

  const selectedDocument = useMemo(
    () => documents.find(document => document.id === selectedDocId) ?? documents[0] ?? null,
    [documents, selectedDocId],
  )

  useEffect(() => {
    if (!selectedDocument) {
      setSelectedDocId(null)
      setDraft({
        ...EMPTY_DRAFT,
        role_profile: roleFilter,
        knowledge_scope: scopeFilter || EMPTY_DRAFT.knowledge_scope,
      })
      return
    }
    if (!selectedDocId || !documents.some(document => document.id === selectedDocId)) {
      setSelectedDocId(selectedDocument.id)
    }
    setDraft({
      title: selectedDocument.title,
      content_md: selectedDocument.content_md,
      role_profile: selectedDocument.role_profile,
      knowledge_scope: selectedDocument.knowledge_scope,
      tagsText: selectedDocument.tags.join(', '),
      status: selectedDocument.status,
    })
  }, [documents, roleFilter, scopeFilter, selectedDocId, selectedDocument])

  const saveMutation = useMutation({
    mutationFn: async () => {
      const payload = {
        title: draft.title,
        content_md: draft.content_md,
        role_profile: draft.role_profile,
        knowledge_scope: draft.knowledge_scope,
        tags: draft.tagsText
          .split(',')
          .map(item => item.trim())
          .filter(Boolean),
        status: draft.status,
      }
      if (selectedDocument) {
        return updateKnowledgeDocument(selectedDocument.id, payload)
      }
      return createKnowledgeDocument(payload)
    },
    onSuccess: async document => {
      setSelectedDocId(document.id)
      await qc.invalidateQueries({ queryKey: ['knowledge-documents'] })
    },
  })

  const publishMutation = useMutation({
    mutationFn: async () => {
      if (!selectedDocument) {
        throw new Error('No document selected')
      }
      return publishKnowledgeDocument(selectedDocument.id)
    },
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ['knowledge-documents'] })
    },
  })

  const reindexMutation = useMutation({
    mutationFn: reindexKnowledgeDocuments,
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ['knowledge-documents'] })
    },
  })

  const deleteMutation = useMutation({
    mutationFn: (documentId: string) => deleteKnowledgeDocument(documentId),
    onSuccess: async () => {
      setSelectedDocId(null)
      await qc.invalidateQueries({ queryKey: ['knowledge-documents'] })
    },
  })

  const searchMutation = useMutation({
    mutationFn: () => searchKnowledge({
      query: searchQuery,
      role_profile: roleFilter,
      knowledge_scope: searchScope || null,
      top_k: 5,
    }),
    onSuccess: response => {
      setSearchHits(response.hits)
      setSearchEmbeddingLabel(`${response.embedding_provider} / ${response.embedding_model}`)
    },
  })

  return (
    <div className="max-w-7xl mx-auto p-6 space-y-6">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-white text-xl font-semibold">Knowledge Docs</h1>
          <p className="text-sm text-gray-500 mt-2">
            Manage internal Markdown knowledge docs, publish them into retrieval chunks, and test RAG recall.
          </p>
        </div>
        <button
          type="button"
          onClick={() => reindexMutation.mutate()}
          disabled={reindexMutation.isPending}
          className="px-4 py-2 rounded bg-gray-800 hover:bg-gray-700 text-white text-sm disabled:opacity-50"
        >
          {reindexMutation.isPending ? 'Reindexing...' : 'Reindex Published Docs'}
        </button>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-5 gap-6">
        <div className="xl:col-span-2 space-y-4">
          <div className="bg-gray-900 border border-gray-700 rounded-lg p-4 space-y-3">
            <p className="text-white text-sm font-semibold">Filters</p>
            <div className="flex flex-wrap gap-2">
              {ROLE_OPTIONS.map(role => (
                <button
                  key={role.value}
                  type="button"
                  onClick={() => setRoleFilter(role.value)}
                  className={`rounded border px-3 py-2 text-xs font-medium transition ${
                    roleFilter === role.value
                      ? 'border-blue-500 bg-blue-500/10 text-white'
                      : 'border-gray-700 bg-gray-800 text-gray-300 hover:border-gray-500'
                  }`}
                >
                  {role.label}
                </button>
              ))}
            </div>
            <select
              value={scopeFilter}
              onChange={event => setScopeFilter(event.target.value)}
              className="w-full bg-gray-800 border border-gray-600 rounded px-3 py-2 text-white text-sm"
            >
              <option value="">All knowledge scopes</option>
              {KNOWLEDGE_SCOPES.map(scope => (
                <option key={scope} value={scope}>{scope}</option>
              ))}
            </select>
            <button
              type="button"
              onClick={() => {
                setSelectedDocId(null)
                setDraft({
                  ...EMPTY_DRAFT,
                  role_profile: roleFilter,
                  knowledge_scope: scopeFilter || EMPTY_DRAFT.knowledge_scope,
                })
              }}
              className="w-full px-3 py-2 rounded bg-blue-600 hover:bg-blue-500 text-white text-sm"
            >
              New Document
            </button>
          </div>

          <div className="bg-gray-900 border border-gray-700 rounded-lg">
            <h2 className="text-white font-semibold p-4 border-b border-gray-700 text-sm">
              Documents
            </h2>
            {documents.length === 0 ? (
              <p className="p-4 text-gray-500 text-sm">No documents yet for this filter.</p>
            ) : (
              <div className="divide-y divide-gray-800">
                {documents.map(document => (
                  <div
                    key={document.id}
                    className={`group relative p-4 hover:bg-gray-800 transition cursor-pointer ${
                      selectedDocument?.id === document.id ? 'bg-gray-800 border-l-2 border-blue-500' : ''
                    }`}
                    onClick={() => setSelectedDocId(document.id)}
                  >
                    <div className="flex items-center justify-between gap-3">
                      <p className="text-white text-sm font-medium truncate">{document.title}</p>
                      <div className="flex items-center gap-2 shrink-0">
                        <span className={`text-xs px-2 py-0.5 rounded ${
                          document.status === 'published'
                            ? 'bg-green-900 text-green-300'
                            : 'bg-gray-700 text-gray-300'
                        }`}>
                          {document.status}
                        </span>
                        <button
                          type="button"
                          title="Delete document"
                          onClick={e => {
                            e.stopPropagation()
                            if (window.confirm(`Delete "${document.title}"?`)) {
                              deleteMutation.mutate(document.id)
                            }
                          }}
                          className="opacity-0 group-hover:opacity-100 p-1 rounded text-gray-500 hover:text-red-400 hover:bg-gray-700 transition"
                        >
                          <Trash2 size={13} />
                        </button>
                      </div>
                    </div>
                    <p className="text-gray-500 text-xs mt-1">
                      {document.role_profile.split('_').join(' ')} · {document.knowledge_scope}
                    </p>
                    <p className="text-gray-600 text-xs mt-2">
                      updated {new Date(document.updated_at).toLocaleString()}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>
          <div className="bg-gray-900 border border-gray-700 rounded-lg p-4 space-y-3">
            <div className="flex items-center justify-between">
              <div>
                <h2 className="text-white font-semibold text-sm">RAG Search Test</h2>
                <p className="text-xs text-gray-500 mt-0.5">Inspect which chunks are retrieved and their similarity scores.</p>
              </div>
              <button
                type="button"
                onClick={() => searchMutation.mutate()}
                disabled={!searchQuery.trim() || searchMutation.isPending}
                className="px-3 py-1.5 bg-gray-800 hover:bg-gray-700 text-white rounded text-xs font-medium disabled:opacity-50 shrink-0"
              >
                {searchMutation.isPending ? 'Searching...' : 'Search'}
              </button>
            </div>
            {searchEmbeddingLabel && (
              <p className="text-xs text-gray-500">Embedding index: {searchEmbeddingLabel}</p>
            )}
            <input
              value={searchQuery}
              onChange={event => setSearchQuery(event.target.value)}
              placeholder="Ask a knowledge question..."
              className="w-full bg-gray-800 border border-gray-600 rounded px-3 py-2 text-white text-sm focus:outline-none focus:border-blue-500"
            />
            <select
              value={searchScope}
              onChange={event => setSearchScope(event.target.value)}
              className="w-full bg-gray-800 border border-gray-600 rounded px-3 py-2 text-white text-sm"
            >
              <option value="">All scopes</option>
              {KNOWLEDGE_SCOPES.map(scope => (
                <option key={scope} value={scope}>{scope}</option>
              ))}
            </select>
            {searchHits.length === 0 ? (
              <p className="text-sm text-gray-500">Run a search to inspect retrieved chunks and scores for the selected role.</p>
            ) : (
              <div className="space-y-2 max-h-[480px] overflow-y-auto pr-1">
                {searchHits.map(hit => (
                  <div
                    key={`${hit.document_id}-${hit.chunk_index}`}
                    className="rounded border border-gray-800 bg-gray-950 p-3"
                  >
                    <div className="flex items-center justify-between gap-2 mb-1">
                      <p className="text-xs text-white font-medium truncate">{hit.document_title}</p>
                      <span className="text-xs text-blue-300 font-mono shrink-0">
                        {hit.score.toFixed(4)}
                      </span>
                    </div>
                    <p className="text-xs text-gray-500 mb-2">
                      {hit.knowledge_scope} · chunk {hit.chunk_index}
                    </p>
                    <p className="text-xs text-gray-300 whitespace-pre-wrap leading-relaxed line-clamp-4">
                      {hit.chunk_text}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        <div className="xl:col-span-3 space-y-6">
          <div className="bg-gray-900 border border-gray-700 rounded-lg p-5 space-y-4">
            <div className="flex items-center justify-between gap-3">
              <h2 className="text-white font-semibold text-sm">Document Editor</h2>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => saveMutation.mutate()}
                  disabled={!draft.title.trim() || !draft.content_md.trim() || saveMutation.isPending}
                  className="px-3 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded text-xs font-medium disabled:opacity-50"
                >
                  {saveMutation.isPending ? 'Saving...' : 'Save'}
                </button>
                <button
                  type="button"
                  onClick={() => publishMutation.mutate()}
                  disabled={!selectedDocument || publishMutation.isPending}
                  className="px-3 py-2 bg-green-700 hover:bg-green-600 text-white rounded text-xs font-medium disabled:opacity-50"
                >
                  {publishMutation.isPending ? 'Publishing...' : 'Publish & Reindex'}
                </button>
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-gray-400 mb-1">Title</label>
              <input
                value={draft.title}
                onChange={event => setDraft(prev => ({ ...prev, title: event.target.value }))}
                placeholder="Document title..."
                className="w-full bg-gray-800 border border-gray-600 rounded px-3 py-2 text-white text-sm focus:outline-none focus:border-blue-500"
              />
              <p className="text-xs text-gray-600 mt-1">Used as the document heading in RAG search results. Also prepended to each chunk during embedding — a descriptive title improves retrieval accuracy.</p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <div>
                <label className="block text-xs font-medium text-gray-400 mb-1">Role Profile</label>
                <select
                  value={draft.role_profile}
                  onChange={event => setDraft(prev => ({
                    ...prev,
                    role_profile: event.target.value as RoleProfile,
                  }))}
                  className="w-full bg-gray-800 border border-gray-600 rounded px-3 py-2 text-white text-sm"
                >
                  {ROLE_OPTIONS.map(role => (
                    <option key={role.value} value={role.value}>{role.label}</option>
                  ))}
                </select>
                <p className="text-xs text-gray-600 mt-1">Only agents running under this role can retrieve this document. Prevents knowledge from leaking across roles.</p>
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-400 mb-1">Knowledge Scope</label>
                <select
                  value={draft.knowledge_scope}
                  onChange={event => setDraft(prev => ({
                    ...prev,
                    knowledge_scope: event.target.value,
                  }))}
                  className="w-full bg-gray-800 border border-gray-600 rounded px-3 py-2 text-white text-sm"
                >
                  {KNOWLEDGE_SCOPES.map(scope => (
                    <option key={scope} value={scope}>{scope}</option>
                  ))}
                </select>
                <p className="text-xs text-gray-600 mt-1">Sub-category within a role. The agent can narrow retrieval to a specific scope (e.g. only SOPs, only templates).</p>
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-400 mb-1">Status</label>
                <select
                  value={draft.status}
                  onChange={event => setDraft(prev => ({
                    ...prev,
                    status: event.target.value as 'draft' | 'published',
                  }))}
                  className="w-full bg-gray-800 border border-gray-600 rounded px-3 py-2 text-white text-sm"
                >
                  <option value="draft">draft</option>
                  <option value="published">published</option>
                </select>
                <p className="text-xs text-gray-600 mt-1">Draft: saved but not indexed. Published: chunks are embedded into the vector store and immediately available to the agent.</p>
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-gray-400 mb-1">Tags</label>
              <input
                value={draft.tagsText}
                onChange={event => setDraft(prev => ({ ...prev, tagsText: event.target.value }))}
                placeholder="e.g. returns, volatility, memo"
                className="w-full bg-gray-800 border border-gray-600 rounded px-3 py-2 text-white text-sm focus:outline-none focus:border-blue-500"
              />
              <p className="text-xs text-gray-600 mt-1">Comma-separated keywords for human reference. Not used in vector retrieval — descriptive labels only.</p>
            </div>

            <div>
              <div className="grid grid-cols-2 gap-1 mb-1">
                <label className="text-xs font-medium text-gray-400">Content (Markdown)</label>
                <label className="text-xs font-medium text-gray-400">Preview</label>
              </div>
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                <textarea
                  value={draft.content_md}
                  onChange={event => setDraft(prev => ({
                    ...prev,
                    content_md: event.target.value,
                  }))}
                  rows={18}
                  placeholder="Write Markdown knowledge content..."
                  className="w-full bg-gray-950 border border-gray-700 rounded px-4 py-3 text-gray-100 text-sm resize-y min-h-[420px] focus:outline-none focus:border-blue-500"
                />
                <div className="bg-gray-950 border border-gray-700 rounded p-4 min-h-[420px] overflow-auto">
                  {draft.content_md.trim() ? (
                    <MarkdownRenderer content={draft.content_md} />
                  ) : (
                    <p className="text-sm text-gray-500">Markdown preview will appear here.</p>
                  )}
                </div>
              </div>
            </div>
          </div>

        </div>
      </div>

    </div>
  )
}
