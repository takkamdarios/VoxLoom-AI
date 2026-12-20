"use client";

import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { DemoDayMetric } from "@/lib/types";

const nf = new Intl.NumberFormat("en-US");

/** Daily views for the labeled DEMO workspace only. Never feed this live/connector data without provenance. */
export function DemoViewsChart({ data }: { data: DemoDayMetric[] }) {
  const rows = data.map((d) => ({ day: `Day ${d.day_index}`, index: d.day_index, views: d.views }));
  return (
    <div className="h-64 w-full" role="img" aria-label="DEMO daily views area chart">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={rows} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
          <defs>
            <linearGradient id="demoViews" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#00D9DA" stopOpacity={0.4} />
              <stop offset="100%" stopColor="#00D9DA" stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid stroke="#26324A" strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey="index" tick={{ fill: "#94A3B8", fontSize: 11 }} tickLine={false} axisLine={{ stroke: "#26324A" }} />
          <YAxis
            tick={{ fill: "#94A3B8", fontSize: 11 }}
            tickLine={false}
            axisLine={false}
            width={48}
            tickFormatter={(v: number) => (v >= 1000 ? `${Math.round(v / 100) / 10}k` : String(v))}
          />
          <Tooltip
            cursor={{ stroke: "#10E59A", strokeOpacity: 0.4 }}
            contentStyle={{ background: "#172033", border: "1px solid #26324A", borderRadius: 12, color: "#F8FAFC" }}
            labelFormatter={(v) => `Day ${v}`}
            formatter={(v) => [nf.format(Number(v)), "Views (DEMO)"]}
          />
          <Area type="monotone" dataKey="views" stroke="#00D9DA" strokeWidth={2} fill="url(#demoViews)" />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
