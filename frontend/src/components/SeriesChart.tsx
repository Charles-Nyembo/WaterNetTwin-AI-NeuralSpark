import { CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { COLORS } from "./ui";

interface Serie { key: string; label: string; color: string; dashed?: boolean }

export function hourLabel(ts: string) {
  const d = new Date(ts);
  return `${String(d.getUTCDate()).padStart(2, "0")}/${String(d.getUTCMonth() + 1).padStart(2, "0")} ${String(d.getUTCHours()).padStart(2, "0")}h${String(d.getUTCMinutes()).padStart(2, "0")}`;
}

export default function SeriesChart({ data, series, unit, height = 240, threshold, markerX, yLog }: {
  data: Record<string, any>[]; series: Serie[]; unit?: string; height?: number; threshold?: number;
  markerX?: string; yLog?: boolean;
}) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={data} margin={{ top: 8, right: 16, left: 0, bottom: 0 }}>
        <CartesianGrid stroke="#E2E8F0" strokeDasharray="3 3" />
        <XAxis dataKey="t" tick={{ fontSize: 11, fill: "#64748B" }} minTickGap={40} />
        <YAxis tick={{ fontSize: 11, fill: "#64748B" }} width={56} scale={yLog ? "log" : "auto"}
          domain={yLog ? [1, "auto"] : ["auto", "auto"]} allowDataOverflow={yLog}
          label={unit ? { value: unit, angle: -90, position: "insideLeft", fontSize: 11, fill: "#64748B" } : undefined} />
        <Tooltip contentStyle={{ fontSize: 12 }} formatter={(v: any) => (typeof v === "number" ? v.toFixed(3) : v)} />
        <Legend wrapperStyle={{ fontSize: 12 }} />
        {threshold !== undefined && <ReferenceLine y={threshold} stroke={COLORS.crit} strokeDasharray="6 4" label={{ value: "seuil", fontSize: 11, fill: COLORS.crit }} />}
        {markerX && <ReferenceLine x={markerX} stroke={COLORS.warn} label={{ value: "alarme", fontSize: 11, fill: COLORS.warn }} />}
        {series.map((s) => (
          <Line key={s.key} type="monotone" dataKey={s.key} name={s.label} stroke={s.color} dot={false}
            strokeWidth={2} strokeDasharray={s.dashed ? "5 4" : undefined} connectNulls isAnimationActive={false} />
        ))}
      </LineChart>
    </ResponsiveContainer>
  );
}
