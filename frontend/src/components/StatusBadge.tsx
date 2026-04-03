interface Props {
  status: string
}

const STATUS_STYLES: Record<string, string> = {
  pending: 'bg-gray-700 text-gray-300',
  running: 'bg-blue-900 text-blue-300 animate-pulse',
  completed: 'bg-green-900 text-green-300',
  failed: 'bg-red-900 text-red-300',
  awaiting_approval: 'bg-yellow-900 text-yellow-300',
  blocked: 'bg-orange-900 text-orange-300',
  approved: 'bg-green-900 text-green-300',
  rejected: 'bg-red-900 text-red-300',
  fresh: 'bg-green-900 text-green-300',
  stale: 'bg-red-900 text-red-300',
  empty: 'bg-gray-700 text-gray-300',
  unknown: 'bg-gray-700 text-gray-300',
}

export default function StatusBadge({ status }: Props) {
  return (
    <span className={`px-2 py-0.5 rounded text-xs font-mono ${STATUS_STYLES[status] ?? 'bg-gray-700 text-gray-300'}`}>
      {status}
    </span>
  )
}
