import { useQuery } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { useEffect } from "react"
import { Users, Target, Handshake, Clock, ArrowRight } from "lucide-react"

import DashboardCharts from "@/components/Common/DashboardCharts"
import DataStats from "@/components/Common/DataStats"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import useAuth from "@/hooks/useAuth"
import { usePageTitle } from "@/routes/_layout"

export const Route = createFileRoute("/_layout/")({
  component: Dashboard,
  head: () => ({
    meta: [
      {
        title: "Dashboard - FastAPI Template",
      },
    ],
  }),
})

function StatCard({ title, value, icon: Icon, color }: { title: string; value: number; icon: any; color: string }) {
  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
        <CardTitle className="text-sm font-medium">{title}</CardTitle>
        <Icon className={`h-4 w-4 ${color}`} />
      </CardHeader>
      <CardContent>
        <div className="text-2xl font-bold">{value}</div>
      </CardContent>
    </Card>
  )
}

function EmployeeDashboard() {
  const fetchApi = (url: string) =>
    fetch(`${import.meta.env.VITE_API_URL}${url}`, {
      headers: { Authorization: `Bearer ${localStorage.getItem("access_token")}` },
    }).then((res) => res.json())

  const { data: potentialData } = useQuery({
    queryFn: () => fetchApi("/api/v1/crm/users/potential?skip=0&limit=100"),
    queryKey: ["employee-potential"],
  })
  const { data: intendedData } = useQuery({
    queryFn: () => fetchApi("/api/v1/crm/users/intended?skip=0&limit=100"),
    queryKey: ["employee-intended"],
  })
  const { data: customersData } = useQuery({
    queryFn: () => fetchApi("/api/v1/crm/customers?skip=0&limit=100"),
    queryKey: ["employee-customers"],
  })

  const stats = {
    potential: potentialData?.datas?.total || 0,
    intended: intendedData?.datas?.total || 0,
    customers: customersData?.datas?.total || 0,
  }

  const pendingUsers = (intendedData?.datas?.items || []).slice(0, 5)

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold">工作台</h2>
        <p className="text-sm text-muted-foreground">快速了解您的工作进展</p>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        <StatCard title="潜在用户" value={stats.potential} icon={Users} color="text-blue-500" />
        <StatCard title="意向用户" value={stats.intended} icon={Target} color="text-orange-500" />
        <StatCard title="签约客户" value={stats.customers} icon={Handshake} color="text-green-500" />
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base flex items-center gap-2">
            <Clock className="h-4 w-4" />
            待跟进用户
          </CardTitle>
        </CardHeader>
        <CardContent>
          {pendingUsers.length === 0 ? (
            <p className="text-sm text-muted-foreground text-center py-4">暂无待跟进用户</p>
          ) : (
            <div className="space-y-3">
              {pendingUsers.map((user: any) => (
                <div key={user.id} className="flex items-center justify-between p-3 rounded-lg bg-muted/50">
                  <div className="space-y-1">
                    <p className="font-medium text-sm">{user.name}</p>
                    <p className="text-xs text-muted-foreground">{user.contact_info}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge variant={user.intention_level === "high" ? "destructive" : user.intention_level === "medium" ? "default" : "secondary"}>
                      {user.intention_level === "high" ? "高" : user.intention_level === "medium" ? "中" : "低"}
                    </Badge>
                    <Badge variant="outline">{user.status}</Badge>
                  </div>
                </div>
              ))}
              <Button variant="ghost" size="sm" className="w-full">
                查看全部 <ArrowRight className="ml-2 h-4 w-4" />
              </Button>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  )
}

function AdminDashboard() {
  return (
    <div className="space-y-6">
      <DataStats />
      <DashboardCharts />
    </div>
  )
}

function CustomerDashboard() {
  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold">欢迎</h2>
        <p className="text-sm text-muted-foreground">使用AI工作流开始</p>
      </div>
    </div>
  )
}

function Dashboard() {
  const { user: currentUser } = useAuth()
  const { setTitle } = usePageTitle()

  useEffect(() => {
    setTitle("首页")
    return () => setTitle("")
  }, [setTitle])

  const isAdmin = currentUser?.is_superuser || currentUser?.user_type === "admin"
  const isEmployee = currentUser?.user_type === "employee"

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl truncate max-w-sm">
          Hi, {currentUser?.full_name || currentUser?.email}
        </h1>
        <p className="text-muted-foreground">
          {new Date().toLocaleDateString("zh-CN", { weekday: "long", year: "numeric", month: "long", day: "numeric" })}
        </p>
      </div>

      {isEmployee ? <EmployeeDashboard /> : isAdmin ? <AdminDashboard /> : <CustomerDashboard />}
    </div>
  )
}
