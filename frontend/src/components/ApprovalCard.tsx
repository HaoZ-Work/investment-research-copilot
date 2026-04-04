import { useMutation, useQueryClient } from '@tanstack/react-query'
import { approveRequest, rejectRequest } from '../api/client'
import type { ApprovalRequest } from '../types'
import { CheckCircle, XCircle } from 'lucide-react'

interface Props {
  approval: ApprovalRequest
}

export default function ApprovalCard({ approval }: Props) {
  const qc = useQueryClient()

  const onSuccess = () => {
    qc.invalidateQueries({ queryKey: ['approvals'] })
    qc.invalidateQueries({ queryKey: ['run', approval.run_id] })
  }

  const approveMutation = useMutation({
    mutationFn: () => approveRequest(approval.id),
    onSuccess,
    onError: (err: unknown) => {
      console.error('Approve failed', err)
    },
  })

  const rejectMutation = useMutation({
    mutationFn: () => rejectRequest(approval.id),
    onSuccess,
    onError: (err: unknown) => {
      console.error('Reject failed', err)
    },
  })

  const isDecided = approval.status !== 'pending'

  return (
    <div className="bg-yellow-950 border border-yellow-700 rounded-lg p-4">
      <div className="flex items-start justify-between">
        <div>
          <span className="text-yellow-400 font-semibold text-sm">Approval Required</span>
          <h3 className="text-white font-mono mt-1">{approval.action_type}</h3>
        </div>
        {isDecided && (
          <span
            className={`text-xs px-2 py-1 rounded font-mono ${
              approval.status === 'approved' ? 'bg-green-900 text-green-300' : 'bg-red-900 text-red-300'
            }`}
          >
            {approval.status} by {approval.decided_by}
          </span>
        )}
      </div>

      <pre className="mt-2 text-xs text-gray-300 bg-gray-900 p-2 rounded overflow-auto max-h-32">
        {JSON.stringify(approval.payload, null, 2)}
      </pre>

      {!isDecided && (
        <div className="flex flex-col gap-2 mt-3">
          <div className="flex gap-3">
            <button
              onClick={() => approveMutation.mutate()}
              disabled={approveMutation.isPending || rejectMutation.isPending}
              className="flex items-center gap-1 px-3 py-1.5 bg-green-700 hover:bg-green-600 text-white text-sm rounded disabled:opacity-50"
            >
              <CheckCircle size={14} />
              {approveMutation.isPending ? 'Approving…' : 'Approve'}
            </button>
            <button
              onClick={() => rejectMutation.mutate()}
              disabled={approveMutation.isPending || rejectMutation.isPending}
              className="flex items-center gap-1 px-3 py-1.5 bg-red-700 hover:bg-red-600 text-white text-sm rounded disabled:opacity-50"
            >
              <XCircle size={14} />
              {rejectMutation.isPending ? 'Rejecting…' : 'Reject'}
            </button>
          </div>
          {(approveMutation.isError || rejectMutation.isError) && (
            <p className="text-red-400 text-xs">
              Action failed — check backend logs.
            </p>
          )}
        </div>
      )}
    </div>
  )
}
