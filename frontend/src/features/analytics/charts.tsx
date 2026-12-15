import type { ReactNode } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  LabelList,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import Card from '../../components/common/Card'
import EmptyState from '../../components/common/EmptyState'
import { formatDate } from '../../utils/dates'

const TEAL = '#0d9488'
const AMBER = '#b45309'
const GRID = '#e2e8f0'
const tick = { fill: '#475569', fontSize: 13 }
const tooltipStyle = { borderRadius: 8, borderColor: '#cbd5e1', color: '#1e293b' }
const ROW_HEIGHT = 40

interface ChartCardProps {
  title: string
  description?: string
  columns: string[]
  /** The same values as the chart, for readers who cannot use it. */
  rows: (string | number)[][]
  children: ReactNode
}

function ChartCard({ title, description, columns, rows, children }: ChartCardProps) {
  return (
    <Card title={title} className="min-w-0">
      {description && <p className="-mt-2 mb-4 text-sm text-slate-600">{description}</p>}
      {rows.length === 0 ? (
        <EmptyState title="No visits in this period" />
      ) : (
        <>
          <div role="img" aria-label={`${title}. The values are in the table below.`}>
            {children}
          </div>
          <details className="mt-3 text-sm">
            <summary className="text-teal-800">Show values</summary>
            <div className="mt-2 max-h-72 overflow-auto">
              <table className="w-full text-left tabular-nums">
                <caption className="sr-only">{title}</caption>
                <thead>
                  <tr className="border-b border-slate-200 text-slate-600">
                    {columns.map((column) => (
                      <th key={column} scope="col" className="py-1.5 pr-4 font-medium">
                        {column}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {rows.map(([name, ...values], index) => (
                    <tr key={index} className="border-b border-slate-100">
                      <th scope="row" className="py-1.5 pr-4 font-normal">
                        {name}
                      </th>
                      {values.map((value, position) => (
                        <td key={position} className="py-1.5 pr-4">
                          {value}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        </>
      )}
    </Card>
  )
}

const shortDate = (date: string) => formatDate(date).split(' ').slice(1, 3).join(' ')

interface TrendProps {
  title: string
  description?: string
  data: { date: string; total: number; completed: number }[]
}

export function VisitTrend({ title, description, data }: TrendProps) {
  const hasVisits = data.some(({ total }) => total > 0)
  return (
    <ChartCard
      title={title}
      description={description}
      columns={['Date', 'All visits', 'Completed']}
      rows={
        hasVisits
          ? data.map(({ date, total, completed }) => [formatDate(date), total, completed])
          : []
      }
    >
      <ResponsiveContainer width="100%" height={280}>
        <LineChart data={data} margin={{ top: 8, right: 16, left: -16 }} accessibilityLayer={false}>
          <CartesianGrid stroke={GRID} vertical={false} />
          <XAxis
            dataKey="date"
            tickFormatter={shortDate}
            tick={tick}
            tickLine={false}
            axisLine={{ stroke: GRID }}
            minTickGap={32}
          />
          <YAxis allowDecimals={false} tick={tick} tickLine={false} axisLine={false} />
          <Tooltip
            contentStyle={tooltipStyle}
            itemStyle={{ color: '#1e293b' }}
            labelFormatter={(date) => formatDate(String(date))}
          />
          <Legend
            verticalAlign="top"
            align="left"
            iconType="plainline"
            wrapperStyle={{ paddingBottom: 8, paddingLeft: 16 }}
            formatter={(name) => <span className="text-sm text-slate-700">{name}</span>}
          />
          <Line
            dataKey="total"
            name="All visits"
            stroke={TEAL}
            strokeWidth={2}
            dot={false}
            isAnimationActive={false}
          />
          <Line
            dataKey="completed"
            name="Completed"
            stroke={AMBER}
            strokeWidth={2}
            strokeDasharray="5 3"
            dot={false}
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </ChartCard>
  )
}

interface BarsProps {
  title: string
  description?: string
  /** The heading for the names. */
  nameLabel: string
  data: { name: string; value: number }[]
}

/** Horizontal bars, because names are long. One color, because they are one series. */
export function VisitBars({ title, description, nameLabel, data }: BarsProps) {
  const hasVisits = data.some(({ value }) => value > 0)
  return (
    <ChartCard
      title={title}
      description={description}
      columns={[nameLabel, 'Visits']}
      rows={hasVisits ? data.map(({ name, value }) => [name, value]) : []}
    >
      <ResponsiveContainer width="100%" height={data.length * ROW_HEIGHT + 8}>
        <BarChart
          data={data}
          layout="vertical"
          margin={{ right: 40, top: 0, bottom: 0 }}
          accessibilityLayer={false}
        >
          <XAxis type="number" hide />
          <YAxis
            type="category"
            dataKey="name"
            width={132}
            tick={tick}
            tickLine={false}
            axisLine={{ stroke: GRID }}
            interval={0}
          />
          <Tooltip
            contentStyle={tooltipStyle}
            itemStyle={{ color: '#1e293b' }}
            cursor={{ fill: '#f1f5f9' }}
          />
          <Bar
            dataKey="value"
            name="Visits"
            fill={TEAL}
            radius={[0, 4, 4, 0]}
            barSize={18}
            isAnimationActive={false}
          >
            <LabelList dataKey="value" position="right" fill="#334155" fontSize={13} />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </ChartCard>
  )
}
