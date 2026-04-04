import { useEffect, useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { BarChart3, Database, RefreshCw, Sparkles } from 'lucide-react'
import {
  getCatalogTable,
  listCatalogTables,
  runCatalogProfile,
} from '../api/client'
import StatusBadge from '../components/StatusBadge'
import type { DatasetCatalogSummary, RoleProfile } from '../types'

function formatValue(value: unknown): string {
  if (value === null || value === undefined) return '-'
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

function buildAgentPrefill(profile: DatasetCatalogSummary) {
  const roleProfile = (profile.owner_role || 'financial_data_engineer') as RoleProfile
  return {
    roleProfile,
    title: `${profile.table_name} data quality review`,
    description:
      `Review the ${profile.table_name} dataset from a ${roleProfile.split('_').join(' ')} perspective. ` +
      `Use retrieve_docs for the relevant data dictionary or runbook, inspect schema, freshness, row count, ` +
      `ticker coverage, and data quality risks, then return a concise Markdown summary with recommended next actions. ` +
      `Do not inspect GitHub, CI, K8s, or deployment status unless explicitly asked.`,
  }
}

export default function DataCatalog() {
  const [selectedTable, setSelectedTable] = useState<string | null>(null)
  const navigate = useNavigate()
  const qc = useQueryClient()

  const { data: tables = [] } = useQuery({
    queryKey: ['catalog-tables'],
    queryFn: listCatalogTables,
  })

  useEffect(() => {
    if (!selectedTable && tables.length > 0) {
      setSelectedTable(tables[0].table_name)
    }
  }, [selectedTable, tables])

  const selectedSummary = useMemo(
    () => tables.find(table => table.table_name === selectedTable) || null,
    [selectedTable, tables],
  )

  const { data: profile, isLoading: profileLoading } = useQuery({
    queryKey: ['catalog-table', selectedTable],
    queryFn: () => getCatalogTable(selectedTable!),
    enabled: !!selectedTable,
  })

  const profileMutation = useMutation({
    mutationFn: () => runCatalogProfile(selectedTable!),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['catalog-tables'] })
      qc.invalidateQueries({ queryKey: ['catalog-table', selectedTable] })
    },
  })

  return (
    <div className="max-w-7xl mx-auto p-6 grid grid-cols-1 xl:grid-cols-12 gap-6">
      <div className="xl:col-span-4 bg-gray-900 border border-gray-700 rounded-lg">
        <div className="p-4 border-b border-gray-700 flex items-center gap-2">
          <Database size={18} className="text-blue-300" />
          <h2 className="text-white font-semibold">Data Catalog</h2>
        </div>

        {tables.length === 0 ? (
          <p className="p-4 text-sm text-gray-500">No dataset metadata found.</p>
        ) : (
          <div className="divide-y divide-gray-800">
            {tables.map(table => (
              <button
                key={table.table_name}
                type="button"
                onClick={() => setSelectedTable(table.table_name)}
                className={`w-full text-left p-4 transition ${
                  table.table_name === selectedTable ? 'bg-gray-800' : 'hover:bg-gray-800'
                }`}
              >
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="text-sm font-semibold text-white">{table.display_name}</p>
                    <p className="text-xs text-gray-500 font-mono mt-0.5">{table.table_name}</p>
                  </div>
                  <StatusBadge status={table.freshness_status} />
                </div>
                <p className="text-xs text-gray-400 mt-2 line-clamp-2">{table.description}</p>
                <div className="mt-3 flex items-center justify-between text-xs text-gray-500">
                  <span>{table.business_domain}</span>
                  <span>{table.row_count.toLocaleString()} rows</span>
                </div>
                <p className="text-xs text-gray-600 mt-1">
                  latest: {table.latest_date || '-'}
                  {table.days_since_update !== null
                    ? ` · ${table.days_since_update}d ago`
                    : ''}
                </p>
              </button>
            ))}
          </div>
        )}
      </div>

      <div className="xl:col-span-8 bg-gray-900 border border-gray-700 rounded-lg p-5">
        {!profile && profileLoading && (
          <p className="text-sm text-gray-500">Loading dataset profile...</p>
        )}

        {!profile && !profileLoading && (
          <p className="text-sm text-gray-500">Select a dataset from the left to inspect schema and data quality.</p>
        )}

        {profile && (
          <div className="space-y-5">
            <div className="flex flex-col md:flex-row md:items-start justify-between gap-4">
              <div>
                <p className="text-xs font-mono text-gray-500">{profile.table_name}</p>
                <h1 className="text-xl font-semibold text-white mt-1">{profile.display_name}</h1>
                <p className="text-sm text-gray-300 mt-2 max-w-2xl">{profile.description}</p>
                <div className="flex flex-wrap gap-2 mt-3 text-xs">
                  <span className="px-2 py-1 rounded bg-gray-800 text-gray-300">
                    owner: {profile.owner_role}
                  </span>
                  <span className="px-2 py-1 rounded bg-gray-800 text-gray-300">
                    domain: {profile.business_domain}
                  </span>
                  <span className="px-2 py-1 rounded bg-gray-800 text-gray-300">
                    entity: {profile.default_entity_column}
                  </span>
                  <span className="px-2 py-1 rounded bg-gray-800 text-gray-300">
                    time: {profile.default_time_column}
                  </span>
                </div>
              </div>

              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => profileMutation.mutate()}
                  disabled={profileMutation.isPending}
                  className="inline-flex items-center gap-2 px-3 py-2 rounded bg-gray-800 hover:bg-gray-700 text-sm text-white disabled:opacity-60"
                >
                  <RefreshCw size={16} className={profileMutation.isPending ? 'animate-spin' : ''} />
                  {profileMutation.isPending ? 'Profiling...' : 'Run Data Profile'}
                </button>
                <button
                  type="button"
                  onClick={() => {
                    if (!selectedSummary) return
                    navigate('/workspace', { state: { prefillTask: buildAgentPrefill(selectedSummary) } })
                  }}
                  className="inline-flex items-center gap-2 px-3 py-2 rounded bg-blue-600 hover:bg-blue-500 text-sm text-white"
                >
                  <Sparkles size={16} />
                  Ask Agent
                </button>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
                <p className="text-xs text-gray-500">Freshness</p>
                <div className="mt-2 flex items-center gap-2">
                  <StatusBadge status={profile.freshness_status} />
                </div>
                <p className="text-sm text-gray-200 mt-3">
                  Latest: <span className="font-mono">{profile.latest_date || '-'}</span>
                </p>
                <p className="text-xs text-gray-500 mt-1">
                  Threshold: {profile.stale_threshold_days ?? '-'}d · Age: {profile.days_since_update ?? '-'}d
                </p>
              </div>
              <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
                <p className="text-xs text-gray-500">Row Count</p>
                <p className="text-2xl font-semibold text-white mt-2">{profile.row_count.toLocaleString()}</p>
                <p className="text-xs text-gray-500 mt-2">rows in `{profile.table_name}`</p>
              </div>
              <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
                <p className="text-xs text-gray-500">Data Quality</p>
                <p className="text-sm text-gray-200 mt-2">
                  Missing dates: {profile.data_quality_summary.missing_dates_total ?? 0}
                </p>
                <p className="text-sm text-gray-200 mt-1">
                  Anomalies: {profile.data_quality_summary.anomaly_count_total ?? 0}
                </p>
                <p className="text-xs text-gray-500 mt-2 line-clamp-2">
                  {(profile.data_quality_summary.notes || []).join(' ') || 'No notes.'}
                </p>
              </div>
            </div>

            <section>
              <h2 className="text-white font-semibold mb-3 flex items-center gap-2">
                <BarChart3 size={16} className="text-blue-300" />
                Ticker Coverage
              </h2>
              {profile.ticker_coverage.length === 0 ? (
                <p className="text-sm text-gray-500">No entity-level coverage profile available.</p>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                  {profile.ticker_coverage.map(item => (
                    <div key={item.ticker} className="bg-gray-800 border border-gray-700 rounded-lg p-4">
                      <p className="text-sm font-semibold text-white">{item.ticker}</p>
                      <p className="text-xs text-gray-500 mt-1">
                        {item.from_date || '-'} → {item.to_date || '-'}
                      </p>
                      <p className="text-2xl text-white font-semibold mt-3">
                        {item.coverage_pct ?? '-'}%
                      </p>
                      <p className="text-xs text-gray-500 mt-2">
                        {item.days} rows · {item.missing_count ?? 0} missing weekdays · {item.anomaly_count ?? 0} anomalies
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </section>

            <section>
              <h2 className="text-white font-semibold mb-3">Schema</h2>
              <div className="overflow-x-auto border border-gray-700 rounded-lg">
                <table className="min-w-full text-sm">
                  <thead className="bg-gray-800 text-gray-400">
                    <tr>
                      <th className="text-left p-3 font-medium">Column</th>
                      <th className="text-left p-3 font-medium">Type</th>
                      <th className="text-left p-3 font-medium">Nullable</th>
                      <th className="text-left p-3 font-medium">Description</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-800">
                    {profile.columns.map(column => (
                      <tr key={column.name}>
                        <td className="p-3 font-mono text-gray-100">{column.name}</td>
                        <td className="p-3 text-gray-300">{column.type}</td>
                        <td className="p-3 text-gray-300">{column.nullable ? 'YES' : 'NO'}</td>
                        <td className="p-3 text-gray-400">{column.description || '-'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>

            <section>
              <h2 className="text-white font-semibold mb-3">Sample Rows</h2>
              {profile.sample_rows.length === 0 ? (
                <p className="text-sm text-gray-500">No sample rows available.</p>
              ) : (
                <div className="overflow-x-auto border border-gray-700 rounded-lg">
                  <table className="min-w-full text-sm">
                    <thead className="bg-gray-800 text-gray-400">
                      <tr>
                        {Object.keys(profile.sample_rows[0]).map(key => (
                          <th key={key} className="text-left p-3 font-medium">
                            {key}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-800">
                      {profile.sample_rows.map((row, idx) => (
                        <tr key={`${profile.table_name}-sample-${idx}`}>
                          {Object.keys(profile.sample_rows[0]).map(key => (
                            <td key={key} className="p-3 text-gray-300 font-mono">
                              {formatValue(row[key])}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </div>
        )}
      </div>
    </div>
  )
}
