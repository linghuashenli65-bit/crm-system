import { useState } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Calendar, Send } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { toast } from "sonner"

function WriteReport() {
  const queryClient = useQueryClient()
  const today = new Date().toISOString().split("T")[0]

  const [formData, setFormData] = useState({
    report_date: today,
    work_summary: "",
    tomorrow_plan: "",
    remarks: "",
  })

  const createMutation = useMutation({
    mutationFn: async (data: any) => {
      const params = new URLSearchParams({
        report_date: data.report_date,
        work_summary: data.work_summary,
      })
      if (data.tomorrow_plan) {
        params.append("tomorrow_plan", data.tomorrow_plan)
      }
      if (data.remarks) {
        params.append("remarks", data.remarks)
      }

      const res = await fetch(`${import.meta.env.VITE_API_URL}/api/v1/reports`, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${localStorage.getItem("access_token")}`,
          "Content-Type": "application/x-www-form-urlencoded",
        },
        body: params,
      })
      const result = await res.json()
      if (!res.ok) {
        throw new Error(result.messages || result.detail || "提交失败")
      }
      return result
    },
    onSuccess: (data) => {
      if (data.status === 1) {
        toast.success("日报提交成功")
        queryClient.invalidateQueries({ queryKey: ["reports"] })
        setFormData({
          report_date: today,
          work_summary: "",
          tomorrow_plan: "",
          remarks: "",
        })
      } else {
        toast.error(data.messages || "提交失败")
      }
    },
    onError: (error: Error) => {
      toast.error(error.message)
    },
  })

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    createMutation.mutate(formData)
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Calendar className="h-5 w-5" />
          今日工作日报
        </CardTitle>
        <CardDescription>
          填写日期：{formData.report_date}
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit} className="space-y-6">
          <div className="space-y-2">
            <Label htmlFor="report_date">日期</Label>
            <Input
              id="report_date"
              type="date"
              value={formData.report_date}
              onChange={(e) => setFormData({ ...formData, report_date: e.target.value })}
            />
          </div>

          <div className="space-y-2">
            <Label htmlFor="work_summary">今日工作总结 *</Label>
            <Textarea
              id="work_summary"
              placeholder="请输入今日完成的工作内容..."
              rows={6}
              value={formData.work_summary}
              onChange={(e) => setFormData({ ...formData, work_summary: e.target.value })}
              required
            />
          </div>

          <div className="space-y-2">
            <Label htmlFor="tomorrow_plan">明日工作计划</Label>
            <Textarea
              id="tomorrow_plan"
              placeholder="请输入明日工作计划..."
              rows={4}
              value={formData.tomorrow_plan}
              onChange={(e) => setFormData({ ...formData, tomorrow_plan: e.target.value })}
            />
          </div>

          <div className="space-y-2">
            <Label htmlFor="remarks">备注</Label>
            <Textarea
              id="remarks"
              placeholder="其他需要说明的事项..."
              rows={3}
              value={formData.remarks}
              onChange={(e) => setFormData({ ...formData, remarks: e.target.value })}
            />
          </div>

          <Button type="submit" disabled={createMutation.isPending}>
            <Send className="mr-2 h-4 w-4" />
            {createMutation.isPending ? "提交中..." : "提交日报"}
          </Button>
        </form>
      </CardContent>
    </Card>
  )
}

export default WriteReport
