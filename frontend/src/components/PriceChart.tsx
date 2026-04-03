import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer,
} from 'recharts'
import type { DemoPrice } from '../types'

interface Props {
  data: DemoPrice[]
  ticker: string
}

export default function PriceChart({ data, ticker }: Props) {
  const formatted = data.map(d => ({
    date: d.date,
    close: +d.close.toFixed(2),
    pnl: +d.pnl.toFixed(0),
    returns_pct: +(d.returns * 100).toFixed(3),
  }))

  return (
    <div className="bg-gray-800 rounded-lg p-4">
      <h3 className="text-white font-semibold mb-4">{ticker} — Price & PnL</h3>
      <ResponsiveContainer width="100%" height={220}>
        <LineChart data={formatted} margin={{ top: 5, right: 20, left: 0, bottom: 5 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
          <XAxis
            dataKey="date"
            tick={{ fontSize: 10, fill: '#9CA3AF' }}
            tickFormatter={v => v.slice(5)} // MM-DD
          />
          <YAxis yAxisId="price" tick={{ fontSize: 10, fill: '#9CA3AF' }} domain={['auto', 'auto']} />
          <YAxis yAxisId="pnl" orientation="right" tick={{ fontSize: 10, fill: '#9CA3AF' }} />
          <Tooltip
            contentStyle={{ backgroundColor: '#1F2937', border: '1px solid #374151', fontSize: 12 }}
          />
          <Legend wrapperStyle={{ fontSize: 12 }} />
          <Line yAxisId="price" type="monotone" dataKey="close" stroke="#60A5FA" dot={false} name="Close ($)" />
          <Line yAxisId="pnl" type="monotone" dataKey="pnl" stroke="#34D399" dot={false} name="PnL ($)" />
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}
