import { useSuspenseQuery, useMutation, useQueryClient } from "@tanstack/react-query"
import { FileText, Search, Pencil, X, Check } from "lucide-react"
import { useState } from "react"

import PendingItems from "@/components/Pending/PendingItems"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Textarea } from "@/components/ui/textarea"
import { toast } from "sonner"

interface DailyReport {
  id: number
  employee_id: number
  report_date: string
  content: string
  created_at: string
  updated_at: string
}

function getMyReportsQueryOptions() {
  return {
    queryFn: () =>
      fetch(`${import.meta.env.VITE_API_URL}/api/v1/crm/daily-reports/my`, {
        headers: {
          Authorization: `Bearer ${localStorage.getItem("access_token")}`,
        },
      }).then((res) => res.json()),
    queryKey: ["my-daily-reports"],
  }
}

function apiRequest(url: string, method: string, body?: object) {
  return fetch(url, {
    method,
    headers: {
      Authorization: `Bearer ${localStorage.getItem("access_token")}`,
      "Content-Type": "application/json",
    },
    body: body ? JSON.stringify(body) : undefined,
  }).then((res) => res.json())
}

function isToday(dateStr: string): boolean {
  const reportDate = new Date(dateStr)
  const today = new Date()
  return (
    reportDate.getFullYear() === today.getFullYear() &&
    reportDate.getMonth() === today.getMonth() &&
    reportDate.getDate() === today.getDate()
  )
}

function ReportCard({ report }: { report: DailyReport }) {
  const queryClient = useQueryClient()
  const [isEditing, setIsEditing] = useState(false)
  const [editContent, setEditContent] = useState(report.content)
  const today = isToday(report.report_date)

  const updateMutation = useMutation({
    mutationFn: (data: { content: string }) =>
      apiRequest(
        `${import.meta.env.VITE_API_URL}/api/v1/crm/daily-reports/${report.id}`,
        "PATCH",
        data
      ),
    onSuccess: () => {
      toast.success("日报更新成功")
      queryClient.invalidateQueries({ queryKey: ["my-daily-reports"] })
      setIsEditing(false)
    },
    onError: () => {
      toast.error("更新失败，请重试")
    },
  })

  const handleSave = () => {
    if (!editContent.trim()) {
      toast.error("日报内容不能为空")
      return
    }
    updateMutation.mutate({ content: editContent })
  }

  const handleCancel = () => {
    setEditContent(report.content)
    setIsEditing(false)
  }

  const formatDate = (dateStr: string) => {
    const date = new Date(dateStr)
    return date.toLocaleDateString("zh-CN", {
      year: "numeric",
      month: "long",
      day: "numeric",
      weekday: "long",
    })
  }

  return (
    <Card className="hover:shadow-md transition-shadow">
      <CardHeader>
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <FileText className="h-5 w-5 text-primary" />
            <CardTitle className="text-base">{formatDate(report.report_date)}</CardTitle>
          </div>
          <div className="flex items-center gap-2">
            {today && !report.content.includes("[已汇总]") && (
              <Badge variant="outline" className="text-orange-500 border-orange-500">
                今日待汇总
              </Badge>
            )}
            {report.content.includes("[已汇总]") && (
              <Badge variant="default" className="flex items-center gap-1">
                已汇总
              </Badge>
            )}
            {today && !isEditing && (
              <Button variant="ghost" size="icon" onClick={() => setIsEditing(true)}>
                <Pencil className="h-4 w-4" />
              </Button>
            )}
          </div>
        </div>
        <CardDescription>
          提交时间：{new Date(report.created_at).toLocaleString("zh-CN")}
          {report.updated_at !== report.created_at && (
            <span className="ml-2">| 更新时间：{new Date(report.updated_at).toLocaleString("zh-CN")}</span>
          )}
        </CardDescription>
      </CardHeader>
      <CardContent>
        {isEditing ? (
          <div className="space-y-3">
            <Textarea
              value={editContent}
              onChange={(e) => setEditContent(e.target.value)}
              placeholder="请输入今日工作总结..."
              className="min-h-[120px]"
              autoFocus
            />
            <div className="flex justify-end gap-2">
              <Button variant="outline" size="sm" onClick={handleCancel}>
                <X className="h-4 w-4 mr-1" />
                取消
              </Button>
              <Button size="sm" onClick={handleSave} disabled={updateMutation.isPending}>
                <Check className="h-4 w-4 mr-1" />
                保存
              </Button>
            </div>
          </div>
        ) : (
          <p className="text-sm text-muted-foreground whitespace-pre-wrap">
            {report.content || "暂无日报内容"}
          </p>
        )}
      </CardContent>
    </Card>
  )
}

function ReportList() {
  const [searchTerm, setSearchTerm] = useState("")
  const { data, isLoading } = useSuspenseQuery(getMyReportsQueryOptions())

  const reports: DailyReport[] = data?.datas?.items || []

  const filteredReports = reports.filter((report) => {
    const searchLower = searchTerm.toLowerCase()
    return (
      report.content?.toLowerCase().includes(searchLower) ||
      report.report_date?.includes(searchLower)
    )
  })

  // 按日期倒序排列
  const sortedReports = [...filteredReports].sort(
    (a, b) => new Date(b.report_date).getTime() - new Date(a.report_date).getTime()
  )

  // 今日日报排在最前
  const todayIndex = sortedReports.findIndex((r) => isToday(r.report_date))
  let orderedReports = sortedReports
  if (todayIndex > 0) {
    const todayReport = sortedReports[todayIndex]
    orderedReports = [todayReport, ...sortedReports.filter((_, i) => i !== todayIndex)]
  }

  if (isLoading) {
    return <PendingItems />
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-4">
        <div className="relative flex-1 max-w-md">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input
            placeholder="搜索我的日报..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="pl-10"
          />
        </div>
        <Badge variant="secondary">
          共 {orderedReports.length} 条
        </Badge>
      </div>

      {orderedReports.length === 0 ? (
        <Card>
          <CardContent className="flex flex-col items-center justify-center py-12">
            <FileText className="h-12 w-12 text-muted-foreground mb-4" />
            <p className="text-muted-foreground">
              {searchTerm ? "未找到匹配的日报" : "暂无日报记录，请到「写日报」提交今日工作总结"}
            </p>
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4">
          {orderedReports.map((report) => (
            <ReportCard key={report.id} report={report} />
          ))}
        </div>
      )}
    </div>
  )
}

export default ReportList
