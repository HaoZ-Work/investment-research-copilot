import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { listPromptTemplates, getPromptVersions, activatePromptVersion } from '../api/client'
import type { PromptTemplate } from '../types'

export default function PromptRegistry() {
  const [selectedTemplate, setSelectedTemplate] = useState<PromptTemplate | null>(null)
  const qc = useQueryClient()

  const { data: templates = [] } = useQuery({
    queryKey: ['prompt-templates'],
    queryFn: listPromptTemplates,
  })

  const { data: versions = [] } = useQuery({
    queryKey: ['prompt-versions', selectedTemplate?.id],
    queryFn: () => getPromptVersions(selectedTemplate!.id),
    enabled: !!selectedTemplate,
  })

  const activateMutation = useMutation({
    mutationFn: ({ versionId }: { versionId: string }) =>
      activatePromptVersion(selectedTemplate!.id, versionId),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['prompt-versions', selectedTemplate?.id] })
    },
  })

  return (
    <div className="max-w-4xl mx-auto p-6 space-y-6">
      <h1 className="text-white text-xl font-semibold">Prompt Registry</h1>

      {/* Templates list */}
      <div className="bg-gray-900 rounded-lg border border-gray-700">
        <h2 className="text-white font-semibold p-4 border-b border-gray-700 text-sm">Templates</h2>
        {templates.length === 0 ? (
          <p className="p-4 text-gray-500 text-sm">No templates. Seed the database first.</p>
        ) : (
          <div className="divide-y divide-gray-800">
            {templates.map(t => (
              <button
                key={t.id}
                onClick={() => setSelectedTemplate(t)}
                className={`w-full text-left p-4 hover:bg-gray-800 transition-colors ${
                  selectedTemplate?.id === t.id ? 'bg-gray-800 border-l-2 border-blue-500' : ''
                }`}
              >
                <p className="text-white text-sm font-medium">{t.name}</p>
                <p className="text-gray-500 text-xs mt-0.5">{t.task_type} · {t.description}</p>
                <p className="text-gray-600 text-xs mt-1">{new Date(t.created_at).toLocaleString()}</p>
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Versions */}
      {selectedTemplate && (
        <div className="bg-gray-900 rounded-lg border border-gray-700">
          <h2 className="text-white font-semibold p-4 border-b border-gray-700 text-sm">
            Versions — {selectedTemplate.name}
          </h2>
          {versions.length === 0 ? (
            <p className="p-4 text-gray-500 text-sm">No versions.</p>
          ) : (
            <div className="divide-y divide-gray-800">
              {versions.map(v => (
                <div key={v.id} className="p-4">
                  <div className="flex items-center justify-between mb-2">
                    <div className="flex items-center gap-3">
                      <span className="text-white text-sm font-mono">v{v.version}</span>
                      {v.is_active && (
                        <span className="bg-green-900 text-green-300 text-xs px-2 py-0.5 rounded">active</span>
                      )}
                    </div>
                    {!v.is_active && (
                      <button
                        onClick={() => activateMutation.mutate({ versionId: v.id })}
                        disabled={activateMutation.isPending}
                        className="text-xs px-2 py-1 bg-blue-700 hover:bg-blue-600 text-white rounded disabled:opacity-50"
                      >
                        Set Active
                      </button>
                    )}
                  </div>
                  <p className="text-gray-600 text-xs mb-2">{new Date(v.created_at).toLocaleString()}</p>
                  <details>
                    <summary className="text-gray-400 text-xs cursor-pointer hover:text-gray-300">
                      View content
                    </summary>
                    <pre className="mt-2 text-xs text-gray-300 bg-gray-950 p-3 rounded overflow-auto max-h-64 whitespace-pre-wrap">
                      {v.content}
                    </pre>
                  </details>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
