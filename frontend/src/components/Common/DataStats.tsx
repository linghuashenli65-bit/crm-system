import { useSuspenseQuery } from "@tanstack/react-query"
import { Building2, Users, UserPlus, ShoppingCart, TrendingUp, Briefcase } from "lucide-react"
import { Suspense } from "react"

function getStatsQueryOptions() {
  return {
    queryFn: () =>
      fetch(`${import.meta.env.VITE_API_URL}/api/v1/utils/stats`, {
        headers: {
          Authorization: `Bearer ${localStorage.getItem("access_token")}`,
        },
      }).then((res) => res.json()),
    queryKey: ["dashboard-stats"],
  }
}

interface StatCardProps {
  title: string
  value: number
  icon: React.ReactNode
  description: string
  color: string
}

function StatCard({ title, value, icon, description, color }: StatCardProps) {
  return (
    <div className="rounded-xl border bg-card text-card-foreground shadow-sm p-6">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-sm font-medium text-muted-foreground">{title}</p>
          <p className="text-3xl font-bold mt-2">{value}</p>
          <p className="text-xs text-muted-foreground mt-1">{description}</p>
        </div>
        <div className={`p-3 rounded-lg ${color}`}>
          {icon}
        </div>
      </div>
    </div>
  )
}

function StatsContent() {
  const { data } = useSuspenseQuery(getStatsQueryOptions())

  const stats = [
    {
      title: "员工总数",
      value: data.employee_count || 0,
      icon: <Users className="h-6 w-6 text-blue-600" />,
      description: "公司所有员工",
      color: "bg-blue-100",
    },
    {
      title: "部门数量",
      value: data.department_count || 0,
      icon: <Building2 className="h-6 w-6 text-purple-600" />,
      description: "组织架构部门",
      color: "bg-purple-100",
    },
    {
      title: "潜在用户",
      value: data.potential_user_count || 0,
      icon: <UserPlus className="h-6 w-6 text-orange-600" />,
      description: "待跟进潜在客户",
      color: "bg-orange-100",
    },
    {
      title: "意向用户",
      value: data.intended_user_count || 0,
      icon: <TrendingUp className="h-6 w-6 text-green-600" />,
      description: "有意向的目标客户",
      color: "bg-green-100",
    },
    {
      title: "成交客户",
      value: data.customer_count || 0,
      icon: <ShoppingCart className="h-6 w-6 text-red-600" />,
      description: "已签约客户",
      color: "bg-red-100",
    },
    {
      title: "系统用户",
      value: data.user_count || 0,
      icon: <Briefcase className="h-6 w-6 text-indigo-600" />,
      description: "平台注册用户",
      color: "bg-indigo-100",
    },
  ]

  return (
    <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
      {stats.map((stat, index) => (
        <StatCard key={index} {...stat} />
      ))}
    </div>
  )
}

export default function DataStats() {
  return (
    <Suspense fallback={
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {[...Array(6)].map((_, i) => (
          <div key={i} className="h-[140px] animate-pulse rounded-xl border bg-muted" />
        ))}
      </div>
    }>
      <StatsContent />
    </Suspense>
  )
}
