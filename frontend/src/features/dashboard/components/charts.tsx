import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { FunnelRead, StageTimeRead } from '../../../api/types';
import { CANDIDATE_STATE_LABELS, CANDIDATE_STATE_ORDER } from '../../../shared/utils/labels';

// Tono único validado (contraste ≥3:1 sobre blanco); serie única → sin leyenda.
const SERIES_COLOR = '#4f46e5';
const GRID_COLOR = '#e1e0d9';
const AXIS_INK = '#898781';

const TOOLTIP_STYLE = {
  fontSize: 12,
  borderRadius: 8,
  border: '1px solid #e2e8f0',
  boxShadow: '0 4px 12px rgba(15, 23, 42, 0.08)',
};

interface ChartCardProps {
  title: string;
  children: React.ReactNode;
}

function ChartCard({ title, children }: ChartCardProps) {
  return (
    <section className="rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-5">
      <h2 className="mb-4 text-sm font-semibold text-slate-700">{title}</h2>
      {children}
    </section>
  );
}

/** Embudo de reclutamiento: candidatos por etapa, en orden de proceso. */
export function FunnelChart({ funnel }: { funnel: FunnelRead }) {
  const data = CANDIDATE_STATE_ORDER.map((state) => ({
    stage: CANDIDATE_STATE_LABELS[state],
    count: funnel.counts[state] ?? 0,
  }));

  return (
    <ChartCard title={`Embudo de reclutamiento · ${funnel.total} candidatos`}>
      <ResponsiveContainer width="100%" height={320}>
        <BarChart data={data} layout="vertical" margin={{ top: 0, right: 16, bottom: 0, left: 8 }}>
          <CartesianGrid horizontal={false} stroke={GRID_COLOR} strokeWidth={1} />
          <XAxis
            type="number"
            allowDecimals={false}
            tick={{ fontSize: 11, fill: AXIS_INK }}
            axisLine={false}
            tickLine={false}
          />
          <YAxis
            type="category"
            dataKey="stage"
            width={150}
            tick={{ fontSize: 11, fill: AXIS_INK }}
            axisLine={false}
            tickLine={false}
          />
          <Tooltip
            cursor={{ fill: 'rgba(79, 70, 229, 0.06)' }}
            contentStyle={TOOLTIP_STYLE}
            formatter={(value) => [`${String(value)} candidatos`, null]}
          />
          <Bar dataKey="count" fill={SERIES_COLOR} barSize={14} radius={[0, 4, 4, 0]} name="Candidatos" />
        </BarChart>
      </ResponsiveContainer>
    </ChartCard>
  );
}

/** Tiempo promedio (días) que los candidatos pasan en cada etapa. */
export function StageTimesChart({ stageTimes }: { stageTimes: StageTimeRead[] }) {
  const byState = new Map(stageTimes.map((item) => [item.state, item]));
  const data = CANDIDATE_STATE_ORDER.filter((state) => byState.has(state)).map((state) => {
    const item = byState.get(state);
    return {
      stage: CANDIDATE_STATE_LABELS[state],
      days: Number((item?.avg_days ?? 0).toFixed(1)),
      samples: item?.samples ?? 0,
    };
  });

  return (
    <ChartCard title="Tiempo promedio por etapa (días)">
      <ResponsiveContainer width="100%" height={320}>
        <BarChart data={data} layout="vertical" margin={{ top: 0, right: 16, bottom: 0, left: 8 }}>
          <CartesianGrid horizontal={false} stroke={GRID_COLOR} strokeWidth={1} />
          <XAxis
            type="number"
            tick={{ fontSize: 11, fill: AXIS_INK }}
            axisLine={false}
            tickLine={false}
          />
          <YAxis
            type="category"
            dataKey="stage"
            width={150}
            tick={{ fontSize: 11, fill: AXIS_INK }}
            axisLine={false}
            tickLine={false}
          />
          <Tooltip
            cursor={{ fill: 'rgba(79, 70, 229, 0.06)' }}
            contentStyle={TOOLTIP_STYLE}
            formatter={(value, _name, entry) => [
              `${String(value)} días · ${String((entry?.payload as { samples?: number })?.samples ?? 0)} muestras`,
              null,
            ]}
          />
          <Bar dataKey="days" fill={SERIES_COLOR} barSize={14} radius={[0, 4, 4, 0]} name="Días" />
        </BarChart>
      </ResponsiveContainer>
    </ChartCard>
  );
}
