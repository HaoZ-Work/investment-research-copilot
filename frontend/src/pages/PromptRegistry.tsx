import { useEffect, useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  activatePromptVersion,
  createPromptTemplate,
  createPromptVersion,
  getPromptVersions,
  listPromptTemplates,
} from '../api/client'
import EvalPanel from '../components/EvalPanel'
import type { PromptKind, PromptTemplate, RoleProfile } from '../types'

type ActiveSection = PromptKind | 'eval'

const PROMPT_TABS: Array<{ value: ActiveSection; label: string; helper: string }> = [
  {
    value: 'role_prompt',
    label: 'Role Prompts',
    helper: 'System prompts that define role behavior, retrieval style, and output format.',
  },
  {
    value: 'task_template',
    label: 'Task Templates',
    helper: 'Reusable task instructions shown in Workspace to reduce repeated manual input.',
  },
  {
    value: 'eval',
    label: 'Eval Benchmark',
    helper: 'Run fixed benchmark tasks against two prompt versions and compare tool-call metrics.',
  },
]

const ROLE_OPTIONS: Array<{ value: RoleProfile; label: string }> = [
  { value: 'financial_researcher', label: 'Financial Researcher' },
  { value: 'financial_data_engineer', label: 'Financial Data Engineer' },
]

export default function PromptRegistry() {
  const [activeSection, setActiveSection] = useState<ActiveSection>('role_prompt')
  const promptKind = activeSection === 'eval' ? 'role_prompt' : activeSection as PromptKind
  const [roleProfile, setRoleProfile] = useState<RoleProfile>('financial_researcher')
  const [selectedTemplateId, setSelectedTemplateId] = useState<string | null>(null)
  const [newTemplateName, setNewTemplateName] = useState('')
  const [newTemplateDescription, setNewTemplateDescription] = useState('')
  const [draftVersionContent, setDraftVersionContent] = useState('')
  const qc = useQueryClient()

  const { data: templates = [] } = useQuery({
    queryKey: ['prompt-templates', promptKind, roleProfile],
    queryFn: () => listPromptTemplates({ prompt_kind: promptKind, task_type: roleProfile }),
  })

  const selectedTemplate = useMemo(
    () => templates.find(template => template.id === selectedTemplateId) ?? templates[0] ?? null,
    [selectedTemplateId, templates],
  )

  const { data: versions = [] } = useQuery({
    queryKey: ['prompt-versions', selectedTemplate?.id],
    queryFn: () => getPromptVersions(selectedTemplate!.id),
    enabled: !!selectedTemplate?.id,
  })

  const activeVersion = useMemo(
    () => versions.find(version => version.is_active) ?? versions[0] ?? null,
    [versions],
  )

  useEffect(() => {
    if (templates.length === 0) {
      setSelectedTemplateId(null)
      return
    }
    if (!selectedTemplateId || !templates.some(template => template.id === selectedTemplateId)) {
      setSelectedTemplateId(templates[0].id)
    }
  }, [selectedTemplateId, templates])

  useEffect(() => {
    setDraftVersionContent(activeVersion?.content ?? '')
  }, [activeVersion?.id, selectedTemplate?.id])

  const createTemplateMutation = useMutation({
    mutationFn: () => createPromptTemplate({
      name: newTemplateName,
      description: newTemplateDescription,
      prompt_kind: promptKind,
      task_type: roleProfile,
    }),
    onSuccess: async template => {
      setNewTemplateName('')
      setNewTemplateDescription('')
      setSelectedTemplateId(template.id)
      await qc.invalidateQueries({ queryKey: ['prompt-templates', promptKind, roleProfile] })
    },
  })

  const createVersionMutation = useMutation({
    mutationFn: async () => {
      if (!selectedTemplate) {
        throw new Error('No template selected')
      }
      const version = await createPromptVersion(selectedTemplate.id, draftVersionContent)
      await activatePromptVersion(selectedTemplate.id, version.id)
      return version
    },
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ['prompt-versions', selectedTemplate?.id] })
      await qc.invalidateQueries({ queryKey: ['prompt-templates', promptKind, roleProfile] })
      await qc.invalidateQueries({ queryKey: ['task-suggestions', roleProfile] })
    },
  })

  const activateMutation = useMutation({
    mutationFn: ({ templateId, versionId }: { templateId: string; versionId: string }) =>
      activatePromptVersion(templateId, versionId),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ['prompt-versions', selectedTemplate?.id] })
      await qc.invalidateQueries({ queryKey: ['task-suggestions', roleProfile] })
    },
  })

  return (
    <div className="max-w-7xl mx-auto p-6 space-y-6">
      <div>
        <h1 className="text-white text-xl font-semibold">Prompt Registry</h1>
        <p className="text-sm text-gray-500 mt-2">
          Maintain role-level system prompts and reusable task templates with version control.
        </p>
      </div>

      <div className="bg-gray-900 rounded-lg border border-gray-700 p-4 space-y-4">
        <div className="flex flex-wrap gap-2">
          {PROMPT_TABS.map(tab => (
            <button
              key={tab.value}
              type="button"
              onClick={() => setActiveSection(tab.value)}
              className={`rounded px-3 py-2 text-sm font-medium transition ${
                activeSection === tab.value
                  ? 'bg-blue-600 text-white'
                  : 'bg-gray-800 text-gray-300 hover:bg-gray-700'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
        <p className="text-xs text-gray-500">
          {PROMPT_TABS.find(tab => tab.value === activeSection)?.helper}
        </p>
        {activeSection !== 'eval' && (
          <div className="flex flex-wrap gap-2">
            {ROLE_OPTIONS.map(role => (
              <button
                key={role.value}
                type="button"
                onClick={() => setRoleProfile(role.value)}
                className={`rounded border px-3 py-2 text-xs font-medium transition ${
                  roleProfile === role.value
                    ? 'border-blue-500 bg-blue-500/10 text-white'
                    : 'border-gray-700 bg-gray-800 text-gray-300 hover:border-gray-500'
                }`}
              >
                {role.label}
              </button>
            ))}
          </div>
        )}
      </div>

      {activeSection === 'eval' ? (
        <EvalPanel />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
        <div className="lg:col-span-2 space-y-6">
          <div className="bg-gray-900 rounded-lg border border-gray-700 p-4 space-y-3">
            <h2 className="text-white font-semibold text-sm">Create Template</h2>
            <input
              value={newTemplateName}
              onChange={event => setNewTemplateName(event.target.value)}
              placeholder={promptKind === 'role_prompt' ? 'Template name...' : 'Reusable task title...'}
              className="w-full bg-gray-800 border border-gray-600 rounded px-3 py-2 text-white text-sm focus:outline-none focus:border-blue-500"
            />
            <textarea
              value={newTemplateDescription}
              onChange={event => setNewTemplateDescription(event.target.value)}
              placeholder="Short description..."
              rows={3}
              className="w-full bg-gray-800 border border-gray-600 rounded px-3 py-2 text-white text-sm resize-none focus:outline-none focus:border-blue-500"
            />
            <button
              type="button"
              disabled={!newTemplateName.trim() || createTemplateMutation.isPending}
              onClick={() => createTemplateMutation.mutate()}
              className="px-4 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded text-sm disabled:opacity-50"
            >
              {createTemplateMutation.isPending ? 'Creating...' : 'Create Template'}
            </button>
          </div>

          <div className="bg-gray-900 rounded-lg border border-gray-700">
            <h2 className="text-white font-semibold p-4 border-b border-gray-700 text-sm">
              {promptKind === 'role_prompt' ? 'Role Prompt Templates' : 'Task Templates'}
            </h2>
            {templates.length === 0 ? (
              <p className="p-4 text-gray-500 text-sm">
                No templates yet for this role.
              </p>
            ) : (
              <div className="divide-y divide-gray-800">
                {templates.map(template => (
                  <TemplateButton
                    key={template.id}
                    template={template}
                    isSelected={selectedTemplate?.id === template.id}
                    onClick={() => setSelectedTemplateId(template.id)}
                  />
                ))}
              </div>
            )}
          </div>
        </div>

        <div className="lg:col-span-3 bg-gray-900 rounded-lg border border-gray-700">
          {!selectedTemplate ? (
            <p className="p-6 text-gray-500 text-sm">Select or create a template to manage versions.</p>
          ) : (
            <div className="p-5 space-y-5">
              <div>
                <p className="text-xs text-blue-300 uppercase tracking-wide">
                  {selectedTemplate.prompt_kind.split('_').join(' ')} · {selectedTemplate.task_type.split('_').join(' ')}
                </p>
                <h2 className="text-white font-semibold mt-2">{selectedTemplate.name}</h2>
                <p className="text-sm text-gray-500 mt-2">
                  {selectedTemplate.description || 'No description yet.'}
                </p>
              </div>

              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-white font-semibold text-sm">Draft New Version</h3>
                  <button
                    type="button"
                    disabled={!draftVersionContent.trim() || createVersionMutation.isPending}
                    onClick={() => createVersionMutation.mutate()}
                    className="px-3 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded text-xs font-medium disabled:opacity-50"
                  >
                    {createVersionMutation.isPending ? 'Saving...' : 'Save & Activate'}
                  </button>
                </div>
                <textarea
                  value={draftVersionContent}
                  onChange={event => setDraftVersionContent(event.target.value)}
                  rows={14}
                  placeholder={
                    promptKind === 'role_prompt'
                      ? 'Write the role system prompt here...'
                      : 'Write the reusable task instruction here...'
                  }
                  className="w-full bg-gray-950 border border-gray-700 rounded px-4 py-3 text-gray-100 text-sm resize-y min-h-[320px] focus:outline-none focus:border-blue-500"
                />
              </div>

              <div className="border-t border-gray-800 pt-5">
                <h3 className="text-white font-semibold text-sm mb-3">Version History</h3>
                {versions.length === 0 ? (
                  <p className="text-gray-500 text-sm">No versions yet. Save a first version above.</p>
                ) : (
                  <div className="space-y-3">
                    {versions.map(version => (
                      <div key={version.id} className="rounded border border-gray-800 bg-gray-950 p-4">
                        <div className="flex items-center justify-between gap-3">
                          <div className="flex items-center gap-3">
                            <span className="text-white text-sm font-mono">v{version.version}</span>
                            {version.is_active && (
                              <span className="bg-green-900 text-green-300 text-xs px-2 py-0.5 rounded">
                                active
                              </span>
                            )}
                            <span className="text-gray-600 text-xs">
                              {new Date(version.created_at).toLocaleString()}
                            </span>
                          </div>
                          {!version.is_active && (
                            <button
                              type="button"
                              onClick={() => activateMutation.mutate({
                                templateId: selectedTemplate.id,
                                versionId: version.id,
                              })}
                              disabled={activateMutation.isPending}
                              className="text-xs px-2 py-1 bg-gray-800 hover:bg-gray-700 text-white rounded disabled:opacity-50"
                            >
                              Set Active
                            </button>
                          )}
                        </div>
                        <details className="mt-3">
                          <summary className="text-gray-400 text-xs cursor-pointer hover:text-gray-300">
                            View content
                          </summary>
                          <pre className="mt-2 text-xs text-gray-300 bg-black/40 p-3 rounded overflow-auto max-h-64 whitespace-pre-wrap">
                            {version.content}
                          </pre>
                        </details>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
      )}
    </div>
  )
}

function TemplateButton({
  template,
  isSelected,
  onClick,
}: {
  template: PromptTemplate
  isSelected: boolean
  onClick: () => void
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`w-full text-left p-4 hover:bg-gray-800 transition-colors ${
        isSelected ? 'bg-gray-800 border-l-2 border-blue-500' : ''
      }`}
    >
      <p className="text-white text-sm font-medium">{template.name}</p>
      <p className="text-gray-500 text-xs mt-1">{template.description || 'No description'}</p>
      <p className="text-gray-600 text-xs mt-2">{new Date(template.created_at).toLocaleString()}</p>
    </button>
  )
}
