import { Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis, Area, AreaChart } from 'recharts';
import { EmptyState } from './ui.jsx';
import { BarChart3 } from 'lucide-react';
import { useTheme } from '../theme/ThemeContext.jsx';

/** Categorical colours in fixed order. Slot 1 is the brand neon lime so every single-series chart reads as Flexoryn; the rest were checked for colour-blind separation on the dark card surface. Status colours are never used for series. */
export const CHART = ['#c3f400', '#b794f6', '#ff7a3d', '#40c4e0', '#e5679d', '#e0a82e', '#e5e5e5', '#8a8a8a'];

/** Light-theme palette: same order and hues, deeper tones so every slot stays readable on a white card (slot 1 is a deep lime). */
export const CHART_LIGHT = ['#6f9500', '#7c4dcc', '#d9580f', '#0b86a6', '#c2336f', '#a87800', '#2f2f2f', '#8a8a8a'];

const THEMES = {
  dark: { palette: CHART, surface: '#141414', border: '#3a3a3a', text: '#ededed', label: '#bcbcbc', tick: '#8e8e8e', cursor: 'rgba(195,244,0,0.06)' },
  light: { palette: CHART_LIGHT, surface: '#ffffff', border: '#cfd3c0', text: '#1f1f1f', label: '#44443e', tick: '#5c5c55', cursor: 'rgba(95,130,0,0.08)' },
};
/** Chart colours for the current theme (tooltip, axes, legend, slice outlines). */
function useChart() {
  const { theme } = useTheme();
  const t = THEMES[theme] || THEMES.dark;
  return {
    ...t,
    tip: { contentStyle: { background: t.surface, border: `1px solid ${t.border}`, borderRadius: 14, color: t.text, fontSize: 12 }, labelStyle: { color: t.label, fontWeight: 600 }, cursor: { stroke: t.border, fill: t.cursor } },
    axis: { stroke: t.border, tickLine: false, tick: { fill: t.tick, fontSize: 12 } },
    legend: { fontSize: 12, color: t.label },
  };
}

function Frame({ height = 260, empty, children }) {
  if (empty) return <EmptyState icon={BarChart3} title="No data yet" text="This chart fills in as records are added." />;
  return <div style={{ height }} className="w-full"><ResponsiveContainer width="100%" height="100%">{children}</ResponsiveContainer></div>;
}
const hasData = (data, keys) => Array.isArray(data) && data.some((d) => keys.some((k) => Number(d[k]) > 0));

/** series: [{ key, name }]. One series needs no legend; two or more always get one. */
export function TrendLine({ data, xKey, series, height, area, unit, yDomain, formatX, formatY }) {
  const c = useChart();
  const keys = series.map((s) => s.key);
  const Chart = area ? AreaChart : LineChart;
  return (
    <Frame height={height} empty={!hasData(data, keys)}>
      <Chart data={data} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
        <CartesianGrid vertical={false} strokeDasharray="3 3" />
        <XAxis dataKey={xKey} {...c.axis} tickFormatter={formatX} minTickGap={16} />
        <YAxis {...c.axis} width={formatY ? 56 : 44} allowDecimals={false} domain={yDomain} unit={unit} tickFormatter={formatY} />
        <Tooltip {...c.tip} formatter={(v, n) => [formatY ? formatY(v) : unit ? `${v}${unit}` : v, n]} labelFormatter={formatX} />
        {series.length > 1 && <Legend wrapperStyle={c.legend} formatter={(v) => <span style={{ color: c.label }}>{v}</span>} />}
        {series.map((s, i) => (area
          ? <Area isAnimationActive={false} key={s.key} type="monotone" dataKey={s.key} name={s.name} stroke={c.palette[i]} fill={c.palette[i]} fillOpacity={0.16} strokeWidth={2} dot={false} activeDot={{ r: 5, stroke: c.surface, strokeWidth: 2 }} />
          : <Line isAnimationActive={false} key={s.key} type="monotone" dataKey={s.key} name={s.name} stroke={c.palette[i]} strokeWidth={2} dot={{ r: 3, stroke: c.surface, strokeWidth: 2 }} activeDot={{ r: 5, stroke: c.surface, strokeWidth: 2 }} connectNulls />))}
      </Chart>
    </Frame>
  );
}

export function BarBlock({ data, xKey, series, height, stacked, horizontal, unit, formatX, colors }) {
  const c = useChart();
  const keys = series.map((s) => s.key);
  return (
    <Frame height={height} empty={!hasData(data, keys)}>
      <BarChart data={data} layout={horizontal ? 'vertical' : 'horizontal'} margin={{ top: 8, right: 12, left: horizontal ? 24 : -12, bottom: 0 }} barCategoryGap="28%">
        <CartesianGrid horizontal={!horizontal} vertical={Boolean(horizontal)} strokeDasharray="3 3" />
        {horizontal ? <XAxis type="number" {...c.axis} allowDecimals={false} /> : <XAxis dataKey={xKey} {...c.axis} tickFormatter={formatX} interval={0} />}
        {horizontal ? <YAxis type="category" dataKey={xKey} {...c.axis} width={110} tickFormatter={formatX} /> : <YAxis {...c.axis} width={44} allowDecimals={false} unit={unit} />}
        <Tooltip {...c.tip} formatter={(v, n) => [unit ? `${v}${unit}` : v, n]} labelFormatter={formatX} />
        {series.length > 1 && <Legend wrapperStyle={c.legend} formatter={(v) => <span style={{ color: c.label }}>{v}</span>} />}
        {series.map((s, i) => (
          <Bar isAnimationActive={false} key={s.key} dataKey={s.key} name={s.name} stackId={stacked ? 's' : undefined} fill={c.palette[i]} radius={stacked ? 0 : horizontal ? [0, 4, 4, 0] : [4, 4, 0, 0]} stroke={c.surface} strokeWidth={stacked ? 2 : 0} maxBarSize={44}>
            {colors && series.length === 1 && data.map((d, j) => <Cell key={j} fill={colors[j % colors.length]} />)}
          </Bar>
        ))}
      </BarChart>
    </Frame>
  );
}

/** A donut with its own legend and values listed beside it, so identity never depends on colour alone. */
export function Donut({ data, nameKey = 'name', valueKey = 'value', height = 220, colors: colorsProp, centre }) {
  const c = useChart();
  const colors = colorsProp || c.palette;
  const total = (data || []).reduce((a, d) => a + Number(d[valueKey] || 0), 0);
  if (!total) return <EmptyState icon={BarChart3} title="No data yet" />;
  return (
    <div className="flex flex-wrap items-center justify-center gap-4">
      <div style={{ height, width: height }} className="relative shrink-0">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie isAnimationActive={false} data={data} dataKey={valueKey} nameKey={nameKey} innerRadius="62%" outerRadius="92%" paddingAngle={2} stroke={c.surface} strokeWidth={2}>
              {data.map((d, i) => <Cell key={i} fill={colors[i % colors.length]} />)}
            </Pie>
            <Tooltip {...c.tip} />
          </PieChart>
        </ResponsiveContainer>
        {centre && <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center text-center"><span className="h-display text-2xl font-bold text-ink-100">{centre.value}</span><span className="text-xs text-ink-400">{centre.label}</span></div>}
      </div>
      <ul className="w-full min-w-[10rem] flex-1 space-y-2 text-sm">
        {data.map((d, i) => (
          <li key={d[nameKey]} className="flex items-center justify-between gap-3">
            <span className="flex min-w-0 items-center gap-2 text-ink-200"><span className="h-2.5 w-2.5 shrink-0 rounded-sm" style={{ background: colors[i % colors.length] }} /><span className="truncate">{d[nameKey]}</span></span>
            <span className="font-semibold text-ink-100">{d[valueKey]}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
