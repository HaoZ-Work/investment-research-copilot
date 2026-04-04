import React from 'react'
import ReactDOM from 'react-dom/client'
import { QueryClient, QueryClientProvider, useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { BrowserRouter, Routes, Route, NavLink } from 'react-router-dom'
import AgentWorkspace from './pages/AgentWorkspace'
import DataCatalog from './pages/DataCatalog'
import HomePage from './pages/HomePage'
import KnowledgeDocs from './pages/KnowledgeDocs'
import RunDetail from './pages/RunDetail'
import PromptRegistry from './pages/PromptRegistry'
import { listProviders, selectProvider } from './api/client'
import './index.css'

const queryClient = new QueryClient({
  defaultOptions: { queries: { refetchOnWindowFocus: false } },
})

function ProviderSelector() {
  const qc = useQueryClient()
  const { data: providers = [] } = useQuery({
    queryKey: ['providers'],
    queryFn: listProviders,
  })

  const mutation = useMutation({
    mutationFn: selectProvider,
    onSuccess: () => qc.invalidateQueries({ queryKey: ['providers'] }),
  })

  const active = providers.find(p => p.active)

  // Hide from selector: embedding providers (not LLMs) and e2e-mock (test-only, selected via API)
  const HIDDEN = new Set(['api-proxy-embedding', 'e2e-mock'])

  // Providers that exist but cannot be selected right now
  const SELECTABLE_DISABLED = new Set(['api-proxy-claude'])

  const LABEL: Record<string, string> = {
    'api-proxy-google': 'Gemini',
    'api-proxy-claude': 'Claude',
    'api-proxy-gpt': 'GPT',
  }

  const COLOR: Record<string, string> = {
    'api-proxy-google': 'bg-blue-700',
    'api-proxy-claude': 'bg-orange-700',
    'api-proxy-gpt': 'bg-green-700',
  }

  const TOOLTIP: Record<string, string> = {
    'api-proxy-claude': 'Claude is currently unavailable — API key not active',
  }

  const visible = providers.filter(p => !HIDDEN.has(p.name))

  return (
    <div className="flex items-center gap-1 ml-auto">
      <span className="text-gray-500 text-xs mr-1">Model:</span>
      {visible.map(p => {
        const isSelectDisabled = SELECTABLE_DISABLED.has(p.name)
        return (
          <button
            key={p.name}
            onClick={() => !isSelectDisabled && mutation.mutate(p.name)}
            disabled={p.active || mutation.isPending || isSelectDisabled}
            title={TOOLTIP[p.name] ?? p.model}
            className={`px-3 py-1 rounded text-xs font-medium transition-colors ${
              p.active
                ? `${COLOR[p.name] ?? 'bg-gray-600'} text-white`
                : isSelectDisabled
                ? 'bg-gray-800 text-gray-600 opacity-50 cursor-not-allowed'
                : 'bg-gray-800 text-gray-400 hover:text-white hover:bg-gray-700'
            }`}
          >
            {LABEL[p.name] ?? p.display_name}
          </button>
        )
      })}
      {active && (
        <span className="text-gray-600 text-xs ml-1 font-mono hidden sm:inline">
          {active.model}
        </span>
      )}
    </div>
  )
}

function Nav() {
  const linkClass = ({ isActive }: { isActive: boolean }) =>
    `px-4 py-2 rounded text-sm font-medium transition-colors ${
      isActive ? 'bg-blue-600 text-white' : 'text-gray-300 hover:text-white hover:bg-gray-700'
    }`

  return (
    <nav className="bg-gray-900 border-b border-gray-700 px-6 py-3 flex items-center gap-4">
      <NavLink
        to="/"
        className="text-white font-semibold text-base whitespace-nowrap hover:text-blue-200 transition-colors"
        end
      >
        Investment Research Copilot
      </NavLink>
      <NavLink to="/workspace" className={linkClass}>Workspace</NavLink>
      <NavLink to="/catalog" className={linkClass}>Data Catalog</NavLink>
      <NavLink to="/knowledge" className={linkClass}>Knowledge</NavLink>
      <NavLink to="/prompts" className={linkClass}>Prompts</NavLink>
      <ProviderSelector />
    </nav>
  )
}

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <div className="min-h-screen bg-gray-950 text-gray-100">
          <Nav />
          <Routes>
            <Route path="/" element={<HomePage />} />
            <Route path="/workspace" element={<AgentWorkspace />} />
            <Route path="/catalog" element={<DataCatalog />} />
            <Route path="/knowledge" element={<KnowledgeDocs />} />
            <Route path="/runs/:runId" element={<RunDetail />} />
            <Route path="/prompts" element={<PromptRegistry />} />
          </Routes>
        </div>
      </BrowserRouter>
    </QueryClientProvider>
  </React.StrictMode>,
)
