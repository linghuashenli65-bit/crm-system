import { useSuspenseQuery, useQueryClient } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { Suspense, useEffect, useState } from "react"
import { FileText, Calendar, PlayCircle, Loader2, AlertCircle, Mail, Clock, Send } from "lucide-react"

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import PendingItems from "@/components/Pending/PendingItems"
import { usePageTitle } from "@/routes/_layout"

interface DailySummaryItem {
  id: number
  summary_date: string
  summary_content: string
  sent_to_leader: boolean
  sent_at: string | null
  created_by: string
  created_at: string
}

interface WeeklyReportItem {
  id: number
  week_start_date: string
  week_end_date: string
  title: string | null
  content: string
  generated_by: string
  created_at: string
}

function getDailyReportsQueryOptions() {
  return {
    queryFn: () =>
      fetch(`${import.meta.env.VITE_API_URL}/api/v1/reports`, {
        headers: {
          Authorization: `Bearer ${localStorage.getItem("access_token")}`,
        },
      }).then((res) => res.json()),
    queryKey: ["admin-daily-reports"],
  }
}

function getWeeklyReportsQueryOptions() {
  return {
    queryFn: () =>
      fetch(`${import.meta.env.VITE_API_URL}/api/v1/crm/weekly-reports`, {
        headers: {
          Authorization: `Bearer ${localStorage.getItem("access_token")}`,
        },
      }).then((res) => res.json()),
    queryKey: ["admin-weekly-reports"],
  }
}

function formatDate(dateStr: string) {
  const date = new Date(dateStr)
  return date.toLocaleDateString("zh-CN", {
    year: "numeric",
    month: "long",
    day: "numeric",
  })
}

function formatDateTime(dateStr: string) {
  const date = new Date(dateStr)
  return date.toLocaleString("zh-CN", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  })
}

async function triggerTask(path: string) {
  const res = await fetch(`${import.meta.env.VITE_API_URL}/api/v1/scheduler/${path}`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${localStorage.getItem("access_token")}`,
    },
  })
  const json = await res.json()
  return { ok: res.ok, data: json }
}

interface TaskResult {
  status: "success" | "skipped" | "failure"
  message: string
}

async function pollTaskStatus(taskId: string, maxWait = 120000): Promise<TaskResult> {
  const start = Date.now()
  while (Date.now() - start < maxWait) {
    await new Promise((r) => setTimeout(r, 3000))
    const res = await fetch(
      `${import.meta.env.VITE_API_URL}/api/v1/scheduler/task/${taskId}/status`,
      {
        headers: { Authorization: `Bearer ${localStorage.getItem("access_token")}` },
      },
    )
    const json = await res.json()
    const status = json?.datas?.status
    const result = json?.datas?.result

    if (status === "SUCCESS") {
      // 检查是否是 skipped
      if (result?.status === "skipped") {
        const reason = result.reason === "already exists" ? "今日汇总已存在" : "无日报数据"
        return { status: "skipped", message: reason }
      }
      return { status: "success", message: "生成成功" }
    }
    if (status === "FAILURE") return { status: "failure", message: "生成失败，请查看后端日志" }
  }
  return { status: "failure", message: "任务超时，请稍后重试" }
}

function DailyReportsList() {
  const queryClient = useQueryClient()
  const { data } = useSuspenseQuery(getDailyReportsQueryOptions())
  const [selected, setSelected] = useState<DailySummaryItem | null>(null)
  const [open, setOpen] = useState(false)
  const [triggering, setTriggering] = useState(false)
  const [triggerMsg, setTriggerMsg] = useState<{ type: "success" | "error"; text: string } | null>(null)
  const [alertOpen, setAlertOpen] = useState(false)
  const [alertMessage, setAlertMessage] = useState("")

  const reports = data?.datas?.items || []

  function handleOpen(report: DailySummaryItem) {
    setSelected(report)
    setOpen(true)
  }

  function showAlert(message: string) {
    setAlertMessage(message)
    setAlertOpen(true)
  }

  async function handleTrigger() {
    setTriggering(true)
    setTriggerMsg(null)
    try {
      const res = await triggerTask("daily-summary/trigger")
      if (!res.ok) {
        showAlert(res.data?.detail || "提交失败，请检查服务状态")
        return
      }
      if (res.data?.datas?.exists) {
        showAlert(res.data?.message || "已存在，无需重复生成")
        return
      }
      if (!res.data?.datas?.task_id) {
        showAlert("提交失败，请检查服务状态")
        return
      }
      const result = await pollTaskStatus(res.data.datas.task_id)
      if (result.status === "success") {
        setTriggerMsg({ type: "success", text: "日报汇总生成成功！" })
        queryClient.invalidateQueries({ queryKey: ["admin-daily-reports"] })
      } else if (result.status === "skipped") {
        showAlert(result.message)
      } else {
        showAlert(result.message)
      }
    } catch {
      showAlert("请求异常，请重试")
    } finally {
      setTriggering(false)
    }
  }

  const detail = selected ?? ({} as DailySummaryItem)

  return (
    <>
      <div className="space-y-4">
        <div className="flex items-center justify-between mb-4">
          <Badge variant="secondary">共 {data?.datas?.total || reports.length} 条</Badge>
          <div className="flex items-center gap-2">
            {triggerMsg && (
              <span className={`text-sm ${triggerMsg.type === "success" ? "text-green-600" : "text-red-500"}`}>
                {triggerMsg.text}
              </span>
            )}
            <Button size="sm" onClick={handleTrigger} disabled={triggering}>
              <Loader2 className="h-4 w-4 animate-spin" style={{ display: triggering ? 'inline' : 'none' }} />
              <PlayCircle className="h-4 w-4" style={{ display: triggering ? 'none' : 'inline' }} />
              <span>{triggering ? "生成中..." : "生成本日汇总"}</span>
            </Button>
          </div>
        </div>
        <div className="grid gap-4">
          {reports.length === 0 ? (
            <Card>
              <CardContent className="flex flex-col items-center justify-center py-8 gap-4">
                <FileText className="h-10 w-10 text-muted-foreground" />
                <p className="text-muted-foreground">暂无日报汇总记录</p>
                {triggerMsg && (
                  <p className={`text-sm ${triggerMsg.type === "success" ? "text-green-600" : "text-red-500"}`}>
                    {triggerMsg.text}
                  </p>
                )}
              </CardContent>
            </Card>
          ) : (
            reports.map((report: DailySummaryItem) => (
              <Card
                key={report.id}
                className="cursor-pointer transition-all duration-200 hover:border-primary hover:bg-accent hover:shadow-md"
                onClick={() => handleOpen(report)}
              >
                <CardHeader className="pb-2">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <Calendar className="h-4 w-4 text-muted-foreground" />
                      <CardTitle className="text-base">
                        {formatDate(report.summary_date)}
                      </CardTitle>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge variant={report.sent_to_leader ? "default" : "secondary"}>
                        {report.sent_to_leader ? "已发送领导" : "未发送"}
                      </Badge>
                      <Badge variant="outline">{report.created_by}</Badge>
                    </div>
                  </div>
                  <CardDescription>
                    生成时间: {formatDateTime(report.created_at)}
                    {report.sent_at && ` | 发送时间: ${formatDateTime(report.sent_at)}`}
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <p className="text-sm text-muted-foreground whitespace-pre-wrap line-clamp-3">
                    {report.summary_content}
                  </p>
                </CardContent>
              </Card>
            ))
          )}
        </div>
      </div>

      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-w-4xl w-[95vw]">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <Calendar className="h-5 w-5 text-muted-foreground" />
              {detail.summary_date ? formatDate(detail.summary_date) : ""} 日报汇总
            </DialogTitle>
            <DialogDescription>
              {detail.created_by ?? ""} 生成 · {detail.created_at ? formatDateTime(detail.created_at) : ""}
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-4">
            <div className="flex items-center gap-2 flex-wrap">
              <Badge variant={detail.sent_to_leader ? "default" : "secondary"}>
                {detail.sent_to_leader ? "已发送领导" : "未发送"}
              </Badge>
              <Badge variant="outline">{detail.created_by ?? ""}</Badge>
            </div>
            <div className="text-sm text-muted-foreground space-y-1">
              <p>生成时间：{detail.created_at ? formatDateTime(detail.created_at) : ""}</p>
              {detail.sent_at ? (
                <p>发送时间：{formatDateTime(detail.sent_at)}</p>
              ) : null}
            </div>
            <div className="border-t pt-4">
              <h4 className="text-sm font-medium mb-2">汇总内容</h4>
              <p className="text-sm text-muted-foreground whitespace-pre-wrap leading-relaxed">
                {detail.summary_content ?? ""}
              </p>
            </div>
          </div>
        </DialogContent>
      </Dialog>

      <Dialog open={alertOpen} onOpenChange={setAlertOpen}>
        <DialogContent className="w-[280px] p-4">
          <DialogHeader className="space-y-2">
            <DialogTitle className="flex items-center gap-2 text-green-600 text-base">
              <AlertCircle className="h-4 w-4" />
              提示
            </DialogTitle>
          </DialogHeader>
          <div className="py-1">
            <p className="text-sm text-muted-foreground">{alertMessage}</p>
          </div>
          <div className="flex justify-end pt-2">
            <Button size="sm" variant="secondary" onClick={() => setAlertOpen(false)}>
              确定
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </>
  )
}

function WeeklyReportsList() {
  const queryClient = useQueryClient()
  const { data } = useSuspenseQuery(getWeeklyReportsQueryOptions())
  const [selected, setSelected] = useState<WeeklyReportItem | null>(null)
  const [open, setOpen] = useState(false)
  const [triggering, setTriggering] = useState(false)
  const [triggerMsg, setTriggerMsg] = useState<{ type: "success" | "error"; text: string } | null>(null)
  const [alertOpen, setAlertOpen] = useState(false)
  const [alertMessage, setAlertMessage] = useState("")

  const reports = data?.datas?.items || []

  function handleOpen(report: WeeklyReportItem) {
    setSelected(report)
    setOpen(true)
  }

  function showAlert(message: string) {
    setAlertMessage(message)
    setAlertOpen(true)
  }

  async function handleTrigger() {
    setTriggering(true)
    setTriggerMsg(null)
    try {
      const res = await triggerTask("weekly-report/trigger")
      if (!res.ok) {
        showAlert(res.data?.detail || "提交失败，请检查服务状态")
        return
      }
      if (res.data?.datas?.exists) {
        showAlert(res.data?.message || "已存在，无需重复生成")
        return
      }
      if (!res.data?.datas?.task_id) {
        showAlert("提交失败，请检查服务状态")
        return
      }
      const status = await pollTaskStatus(res.data.datas.task_id)
      if (status.status === "success") {
        setTriggerMsg({ type: "success", text: "行业周报生成成功！" })
        queryClient.invalidateQueries({ queryKey: ["admin-weekly-reports"] })
      } else {
        showAlert(status.message)
      }
    } catch {
      showAlert("请求异常，请重试")
    } finally {
      setTriggering(false)
    }
  }

  const detail = selected ?? ({} as WeeklyReportItem)

  return (
    <>
      <div className="space-y-4">
        <div className="flex items-center justify-between mb-4">
          <Badge variant="secondary">共 {data?.datas?.total || reports.length} 条</Badge>
          <div className="flex items-center gap-2">
            {triggerMsg && (
              <span className={`text-sm ${triggerMsg.type === "success" ? "text-green-600" : "text-red-500"}`}>
                {triggerMsg.text}
              </span>
            )}
            <Button size="sm" onClick={handleTrigger} disabled={triggering}>
              <Loader2 className="h-4 w-4 animate-spin" style={{ display: triggering ? 'inline' : 'none' }} />
              <PlayCircle className="h-4 w-4" style={{ display: triggering ? 'none' : 'inline' }} />
              <span>{triggering ? "生成中..." : "生成本周周报"}</span>
            </Button>
          </div>
        </div>
        <div className="grid gap-4">
          {reports.length === 0 ? (
            <Card>
              <CardContent className="flex flex-col items-center justify-center py-8 gap-4">
                <FileText className="h-10 w-10 text-muted-foreground" />
                <p className="text-muted-foreground">暂无行业周报</p>
                {triggerMsg && (
                  <p className={`text-sm ${triggerMsg.type === "success" ? "text-green-600" : "text-red-500"}`}>
                    {triggerMsg.text}
                  </p>
                )}
              </CardContent>
            </Card>
          ) : (
            reports.map((report: WeeklyReportItem) => (
              <Card
                key={report.id}
                className="cursor-pointer transition-all duration-200 hover:border-primary hover:bg-accent hover:shadow-md"
                onClick={() => handleOpen(report)}
              >
                <CardHeader className="pb-2">
                  <div className="flex items-center justify-between">
                    <CardTitle className="text-base">
                      {report.title || `周报 ${report.week_start_date} ~ ${report.week_end_date}`}
                    </CardTitle>
                    <Badge variant="outline">
                      {report.week_start_date} ~ {report.week_end_date}
                    </Badge>
                  </div>
                  <CardDescription>
                    生成方式: {report.generated_by} | 提交时间: {formatDateTime(report.created_at)}
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <p className="text-sm text-muted-foreground whitespace-pre-wrap line-clamp-3">
                    {report.content}
                  </p>
                </CardContent>
              </Card>
            ))
          )}
        </div>
      </div>

      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-w-4xl w-[95vw]">
          <DialogHeader>
            <DialogTitle>
              {detail.title || (detail.week_start_date ? `周报 ${detail.week_start_date} ~ ${detail.week_end_date}` : "")}
            </DialogTitle>
            <DialogDescription>
              {detail.week_start_date ? `${detail.week_start_date} ~ ${detail.week_end_date}` : ""}{detail.generated_by ? ` · ${detail.generated_by}` : ""}
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-4">
            <div className="flex items-center gap-2 flex-wrap">
              <Badge variant="outline">
                {detail.week_start_date ?? ""} ~ {detail.week_end_date ?? ""}
              </Badge>
            </div>
            <div className="text-sm text-muted-foreground space-y-1">
              <p>生成方式：{detail.generated_by ?? ""}</p>
              <p>提交时间：{detail.created_at ? formatDateTime(detail.created_at) : ""}</p>
            </div>
            {detail.content && (
              <div className="border-t pt-4">
                <h4 className="text-sm font-medium mb-2">概述</h4>
                <p className="text-sm text-muted-foreground whitespace-pre-wrap leading-relaxed">
                  {detail.content}
                </p>
              </div>
            )}
            {detail.policy_updates && (
              <div className="border-t pt-4">
                <h4 className="text-sm font-medium mb-2">政策动态</h4>
                <p className="text-sm text-muted-foreground whitespace-pre-wrap leading-relaxed">
                  {detail.policy_updates}
                </p>
              </div>
            )}
            {detail.capital_movements && (
              <div className="border-t pt-4">
                <h4 className="text-sm font-medium mb-2">资本动态</h4>
                <p className="text-sm text-muted-foreground whitespace-pre-wrap leading-relaxed">
                  {detail.capital_movements}
                </p>
              </div>
            )}
            {detail.major_events && (
              <div className="border-t pt-4">
                <h4 className="text-sm font-medium mb-2">重大事件</h4>
                <p className="text-sm text-muted-foreground whitespace-pre-wrap leading-relaxed">
                  {detail.major_events}
                </p>
              </div>
            )}
            {detail.risks_challenges && (
              <div className="border-t pt-4">
                <h4 className="text-sm font-medium mb-2">风险与挑战</h4>
                <p className="text-sm text-muted-foreground whitespace-pre-wrap leading-relaxed">
                  {detail.risks_challenges}
                </p>
              </div>
            )}
            {detail.opportunities_trends && (
              <div className="border-t pt-4">
                <h4 className="text-sm font-medium mb-2">机遇与趋势</h4>
                <p className="text-sm text-muted-foreground whitespace-pre-wrap leading-relaxed">
                  {detail.opportunities_trends}
                </p>
              </div>
            )}
          </div>
        </DialogContent>
      </Dialog>

      <Dialog open={alertOpen} onOpenChange={setAlertOpen}>
        <DialogContent className="w-[280px] p-4">
          <DialogHeader className="space-y-2">
            <DialogTitle className="flex items-center gap-2 text-green-600 text-base">
              <AlertCircle className="h-4 w-4" />
              提示
            </DialogTitle>
          </DialogHeader>
          <div className="py-1">
            <p className="text-sm text-muted-foreground">{alertMessage}</p>
          </div>
          <div className="flex justify-end pt-2">
            <Button size="sm" variant="secondary" onClick={() => setAlertOpen(false)}>
              确定
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </>
  )
}

// ==================== 邮件配置组件 ====================

function EmailConfig() {
  const queryClient = useQueryClient()
  const [dailyTime, setDailyTime] = useState("18:00")
  const [weeklyTime, setWeeklyTime] = useState("18:00")
  const [testEmail, setTestEmail] = useState("")
  const [saving, setSaving] = useState(false)
  const [sending, setSending] = useState(false)
  const [message, setMessage] = useState<{ type: "success" | "error"; text: string } | null>(null)

  // 加载当前配置
  useEffect(() => {
    fetch(`${import.meta.env.VITE_API_URL}/api/v1/users/me`, {
      headers: { Authorization: `Bearer ${localStorage.getItem("access_token")}` },
    })
      .then((res) => res.json())
      .then((data) => {
        if (data.datas?.daily_email_time) setDailyTime(data.datas.daily_email_time)
        if (data.datas?.weekly_email_time) setWeeklyTime(data.datas.weekly_email_time)
      })
  }, [])

  async function handleSave() {
    setSaving(true)
    setMessage(null)
    try {
      const res = await fetch(`${import.meta.env.VITE_API_URL}/api/v1/users/me/email-config`, {
        method: "PUT",
        headers: {
          Authorization: `Bearer ${localStorage.getItem("access_token")}`,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          daily_email_time: dailyTime,
          weekly_email_time: weeklyTime,
        }),
      })
      const data = await res.json()
      if (res.ok) {
        setMessage({ type: "success", text: "邮件配置已保存" })
        queryClient.invalidateQueries({ queryKey: ["admin-daily-reports"] })
      } else {
        setMessage({ type: "error", text: data.detail || "保存失败" })
      }
    } catch {
      setMessage({ type: "error", text: "请求异常，请重试" })
    } finally {
      setSaving(false)
    }
  }

  async function handleSendTest() {
    if (!testEmail) {
      setMessage({ type: "error", text: "请输入收件邮箱" })
      return
    }
    setSending(true)
    setMessage(null)
    try {
      const res = await fetch(
        `${import.meta.env.VITE_API_URL}/api/v1/scheduler/test-email/trigger?email_to=${encodeURIComponent(testEmail)}`,
        {
          method: "POST",
          headers: { Authorization: `Bearer ${localStorage.getItem("access_token")}` },
        }
      )
      const data = await res.json()
      if (res.ok) {
        setMessage({ type: "success", text: `测试邮件已发送到 ${testEmail}` })
      } else {
        setMessage({ type: "error", text: data.detail || "发送失败" })
      }
    } catch {
      setMessage({ type: "error", text: "请求异常，请重试" })
    } finally {
      setSending(false)
    }
  }

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Clock className="h-5 w-5" />
            定时发送配置
          </CardTitle>
          <CardDescription>设置日报和周报的自动发送时间</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="space-y-2">
              <Label htmlFor="daily-time">员工日报发送时间</Label>
              <Input
                id="daily-time"
                type="time"
                value={dailyTime}
                onChange={(e) => setDailyTime(e.target.value)}
              />
              <p className="text-xs text-muted-foreground">每天自动汇总并发送员工日报</p>
            </div>
            <div className="space-y-2">
              <Label htmlFor="weekly-time">行业周报发送时间</Label>
              <Input
                id="weekly-time"
                type="time"
                value={weeklyTime}
                onChange={(e) => setWeeklyTime(e.target.value)}
              />
              <p className="text-xs text-muted-foreground">每周五自动汇总并发送行业周报</p>
            </div>
          </div>
          <Button onClick={handleSave} disabled={saving}>
            {saving && <Loader2 className="h-4 w-4 animate-spin mr-2" />}
            保存配置
          </Button>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Send className="h-5 w-5" />
            测试邮件
          </CardTitle>
          <CardDescription>发送一封测试邮件验证邮件配置是否正常</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex gap-2">
            <Input
              type="email"
              placeholder="输入收件邮箱"
              value={testEmail}
              onChange={(e) => setTestEmail(e.target.value)}
              className="max-w-xs"
            />
            <Button onClick={handleSendTest} disabled={sending}>
              {sending && <Loader2 className="h-4 w-4 animate-spin mr-2" />}
              <Send className="h-4 w-4 mr-2" />
              发送测试邮件
            </Button>
          </div>
          <p className="text-xs text-muted-foreground">
            测试邮件将发送到指定邮箱，用于验证邮件发送功能是否正常
          </p>
        </CardContent>
      </Card>

      {message && (
        <div
          className={`p-4 rounded-lg ${
            message.type === "success" ? "bg-green-50 text-green-700" : "bg-red-50 text-red-700"
          }`}
        >
          {message.text}
        </div>
      )}
    </div>
  )
}

export const Route = createFileRoute("/_layout/admin-reports")({
  component: AdminReports,
  head: () => ({
    meta: [
      {
        title: "报告管理 - FastAPI Cloud",
      },
    ],
  }),
})

function AdminReports() {
  const { setTitle } = usePageTitle()

  useEffect(() => {
    setTitle("报告管理")
    return () => setTitle("")
  }, [setTitle])

  return (
    <div className="flex flex-col gap-6">
      <Tabs defaultValue="daily" className="w-full">
        <TabsList>
          <TabsTrigger value="daily">员工日报</TabsTrigger>
          <TabsTrigger value="weekly">行业周报</TabsTrigger>
          <TabsTrigger value="email">邮件配置</TabsTrigger>
        </TabsList>
        <TabsContent value="daily" className="mt-4">
          <Suspense fallback={<PendingItems />}>
            <DailyReportsList />
          </Suspense>
        </TabsContent>
        <TabsContent value="weekly" className="mt-4">
          <Suspense fallback={<PendingItems />}>
            <WeeklyReportsList />
          </Suspense>
        </TabsContent>
        <TabsContent value="email" className="mt-4">
          <EmailConfig />
        </TabsContent>
      </Tabs>
    </div>
  )
}
