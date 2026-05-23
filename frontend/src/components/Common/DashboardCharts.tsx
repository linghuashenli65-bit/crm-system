import { useSuspenseQuery } from "@tanstack/react-query"
import { TrendingUp, Trophy, Filter } from "lucide-react"
import {
  LineChart,
  Line,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts"
import { Suspense } from "react"
import ReactECharts from "echarts-for-react"

function getCustomerTrendOptions(days = 30) {
  return {
    queryFn: () =>
      fetch(`${import.meta.env.VITE_API_URL}/api/v1/utils/stats/customer-trend?days=${days}`, {
        headers: {
          Authorization: `Bearer ${localStorage.getItem("access_token")}`,
        },
      }).then((res) => res.json()),
    queryKey: ["customer-trend", days],
  }
}

function getEmployeeRankOptions(limit = 10) {
  return {
    queryFn: () =>
      fetch(`${import.meta.env.VITE_API_URL}/api/v1/utils/stats/employee-rank?limit=${limit}`, {
        headers: {
          Authorization: `Bearer ${localStorage.getItem("access_token")}`,
        },
      }).then((res) => res.json()),
    queryKey: ["employee-rank", limit],
  }
}

function getFunnelOptions() {
  return {
    queryFn: () =>
      fetch(`${import.meta.env.VITE_API_URL}/api/v1/utils/stats/funnel`, {
        headers: {
          Authorization: `Bearer ${localStorage.getItem("access_token")}`,
        },
      }).then((res) => res.json()),
    queryKey: ["funnel-data"],
  }
}

interface ChartCardProps {
  title: string
  icon: React.ReactNode
  children: React.ReactNode
}

function ChartCard({ title, icon, children }: ChartCardProps) {
  return (
    <div className="rounded-xl border bg-card text-card-foreground shadow-sm p-6">
      <div className="flex items-center gap-2 mb-4">
        {icon}
        <h3 className="font-semibold text-lg">{title}</h3>
      </div>
      {children}
    </div>
  )
}

function TrendChart() {
  const { data } = useSuspenseQuery(getCustomerTrendOptions(30))

  if (!data || data.length === 0) {
    return (
      <div className="h-[300px] flex items-center justify-center text-muted-foreground">
        暂无数据
      </div>
    )
  }

  return (
    <ResponsiveContainer width="100%" height={300}>
      <LineChart data={data}>
        <CartesianGrid strokeDasharray="3 3" className="stroke-muted" />
        <XAxis dataKey="date" tick={{ fontSize: 12 }} className="fill-muted-foreground" />
        <YAxis tick={{ fontSize: 12 }} className="fill-muted-foreground" />
        <Tooltip
          contentStyle={{
            backgroundColor: "hsl(var(--card))",
            border: "1px solid hsl(var(--border))",
            borderRadius: "8px",
          }}
          itemStyle={{ color: "hsl(var(--foreground))" }}
          labelStyle={{ color: "hsl(var(--foreground))" }}
        />
        <Line
          type="monotone"
          dataKey="count"
          stroke="#3b82f6"
          strokeWidth={2}
          dot={{ fill: "#3b82f6", strokeWidth: 2 }}
          activeDot={{ r: 6 }}
          name="成交数"
        />
      </LineChart>
    </ResponsiveContainer>
  )
}

function RankChart() {
  const { data } = useSuspenseQuery(getEmployeeRankOptions(10))

  if (!data || data.length === 0) {
    return (
      <div className="h-[300px] flex items-center justify-center text-muted-foreground">
        暂无数据
      </div>
    )
  }

  return (
    <ResponsiveContainer width="100%" height={300}>
      <BarChart data={data}>
        <CartesianGrid strokeDasharray="3 3" className="stroke-muted" />
        <XAxis
          dataKey="name"
          tick={{ fontSize: 12 }}
          className="fill-muted-foreground"
        />
        <YAxis tick={{ fontSize: 12 }} className="fill-muted-foreground" />
        <Tooltip
          contentStyle={{
            backgroundColor: "hsl(var(--card))",
            border: "1px solid hsl(var(--border))",
            borderRadius: "8px",
          }}
          itemStyle={{ color: "hsl(var(--foreground))" }}
          labelStyle={{ color: "hsl(var(--foreground))" }}
        />
        <Bar dataKey="count" fill="#22c55e" radius={[4, 4, 0, 0]} name="成交数" />
      </BarChart>
    </ResponsiveContainer>
  )
}

function FunnelChart() {
  const { data } = useSuspenseQuery(getFunnelOptions())

  if (!data || !Array.isArray(data) || data.length === 0) {
    return (
      <div className="h-[300px] flex items-center justify-center text-muted-foreground">
        暂无数据
      </div>
    )
  }

  const total = data.reduce((sum: number, item: { value: number }) => sum + item.value, 0)

  const option = {
    tooltip: {
      trigger: "item",
      formatter: "{b}: {c} ({d}%)",
      backgroundColor: "rgba(255,255,255,0.95)",
      borderColor: "#eee",
      textStyle: { color: "#333" },
    },
    legend: {
      orient: "vertical",
      left: "5%",
      bottom: "10%",
      itemGap: 12,
      itemWidth: 10,
      itemHeight: 10,
      icon: "circle",
      textStyle: { fontSize: 12, color: "#555" },
    },
    series: [
      {
        name: "客户",
        type: "pie",
        radius: ["55%", "80%"],
        center: ["55%", "45%"],
        avoidLabelOverlap: false,
        itemStyle: {
          borderRadius: 8,
          borderColor: "#fff",
          borderWidth: 3,
        },
        label: {
          show: false,
        },
        emphasis: {
          scaleSize: 6,
          shadowBlur: 20,
          shadowColor: "rgba(0, 0, 0, 0.15)",
        },
        data: data.map((item: { name: string; value: number; fill: string }) => ({
          name: item.name,
          value: item.value,
          itemStyle: {
            color: item.fill,
          },
        })),
        graphic: {
          type: "text",
          left: "54%",
          top: "42%",
          style: {
            text: `共 ${total} 人`,
            textAlign: "center",
            fill: "#333",
            fontSize: 14,
            fontWeight: "bold",
          },
        },
      },
    ],
    animationDuration: 1200,
    animationEasing: "cubicInOut",
  }

  return <ReactECharts option={option} style={{ height: 300 }} />
}

export default function DashboardCharts() {
  return (
    <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
      <ChartCard title="每日成交趋势" icon={<TrendingUp className="h-5 w-5 text-blue-500" />}>
        <Suspense fallback={<div className="h-[300px] animate-pulse bg-muted rounded" />}>
          <TrendChart />
        </Suspense>
      </ChartCard>

      <ChartCard title="员工成交排行" icon={<Trophy className="h-5 w-5 text-green-500" />}>
        <Suspense fallback={<div className="h-[300px] animate-pulse bg-muted rounded" />}>
          <RankChart />
        </Suspense>
      </ChartCard>

      <ChartCard title="客户转化漏斗" icon={<Filter className="h-5 w-5 text-orange-500" />}>
        <Suspense fallback={<div className="h-[300px] animate-pulse bg-muted rounded" />}>
          <FunnelChart />
        </Suspense>
      </ChartCard>
    </div>
  )
}
