import { useState, useEffect } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Mail, Clock, Save, Loader2 } from "lucide-react"

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Button } from "@/components/ui/button"
import { toast } from "sonner"

interface UserInfo {
  id: number
  email: string
  full_name?: string
  is_superuser: boolean
  user_type: string
  daily_email_time: string
  weekly_email_time: string
}

function EmailConfigPage() {
  const queryClient = useQueryClient()
  const [config, setConfig] = useState({
    daily_email_time: "09:00",
    weekly_email_time: "09:00",
  })

  // 获取当前用户信息
  const { data: userData } = useQuery({
    queryKey: ["currentUser"],
    queryFn: async () => {
      const res = await fetch(`${import.meta.env.VITE_API_URL}/api/v1/users/me`, {
        headers: {
          Authorization: `Bearer ${localStorage.getItem("access_token")}`,
        },
      })
      if (!res.ok) throw new Error("获取用户信息失败")
      return res.json()
    },
  })

  useEffect(() => {
    if (userData?.datas) {
      const user: UserInfo = userData.datas
      setConfig({
        daily_email_time: user.daily_email_time || "09:00",
        weekly_email_time: user.weekly_email_time || "09:00",
      })
    }
  }, [userData])

  // 保存配置
  const saveConfig = useMutation({
    mutationFn: async () => {
      const res = await fetch(`${import.meta.env.VITE_API_URL}/api/v1/users/me/email-config`, {
        method: "PUT",
        headers: {
          Authorization: `Bearer ${localStorage.getItem("access_token")}`,
          "Content-Type": "application/json",
        },
        body: JSON.stringify(config),
      })
      if (!res.ok) throw new Error("保存失败")
      return res.json()
    },
    onSuccess: () => {
      toast.success("配置保存成功")
      queryClient.invalidateQueries({ queryKey: ["currentUser"] })
    },
    onError: () => {
      toast.error("保存失败，请重试")
    },
  })

  const handleSave = () => {
    saveConfig.mutate()
  }

  const isSaving = saveConfig.isPending

  return (
    <div className="space-y-6 max-w-2xl">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Mail className="h-5 w-5" />
            邮件发送配置
          </CardTitle>
          <CardDescription>
            配置日报汇总和行业周报的自动发送时间
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-6">
          {/* 说明 */}
          <div className="bg-muted/50 rounded-lg p-4 text-sm text-muted-foreground">
            <p className="mb-2">
              <strong>注意：</strong>系统会自动将日报汇总和行业周报发送给所有管理员。
            </p>
            <p>确保您作为管理员的邮箱地址正确有效。</p>
          </div>

          {/* 分割线 */}
          <div className="border-t" />

          {/* 定时发送时间 */}
          <div className="space-y-4">
            <h3 className="text-sm font-medium flex items-center gap-2">
              <Clock className="h-4 w-4" />
              自动发送时间
            </h3>

            <div className="space-y-2">
              <Label htmlFor="daily_time">日报汇总发送时间</Label>
              <Input
                id="daily_time"
                type="time"
                value={config.daily_email_time}
                onChange={(e) => setConfig({ ...config, daily_email_time: e.target.value })}
                className="w-40"
              />
              <p className="text-xs text-muted-foreground">
                每天自动发送前一天的日报汇总邮件（默认 09:00）
              </p>
            </div>

            <div className="space-y-2">
              <Label htmlFor="weekly_time">行业周报发送时间</Label>
              <Input
                id="weekly_time"
                type="time"
                value={config.weekly_email_time}
                onChange={(e) => setConfig({ ...config, weekly_email_time: e.target.value })}
                className="w-40"
              />
              <p className="text-xs text-muted-foreground">
                每周一自动发送上周的行业周报邮件（默认 09:00）
              </p>
            </div>
          </div>

          {/* 保存按钮 */}
          <div className="flex justify-end pt-4">
            <Button onClick={handleSave} disabled={isSaving}>
              {isSaving && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
              <Save className="mr-2 h-4 w-4" />
              保存配置
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* 说明 */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">定时任务说明</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2 text-sm text-muted-foreground">
          <div className="flex items-start gap-2">
            <span className="text-primary font-medium">1.</span>
            <span>每天 22:00 系统自动汇总当日员工日报</span>
          </div>
          <div className="flex items-start gap-2">
            <span className="text-primary font-medium">2.</span>
            <span>每周五 22:30 系统自动生成行业周报</span>
          </div>
          <div className="flex items-start gap-2">
            <span className="text-primary font-medium">3.</span>
            <span>每天 {config.daily_email_time} 发送前一天的日报汇总邮件给所有管理员</span>
          </div>
          <div className="flex items-start gap-2">
            <span className="text-primary font-medium">4.</span>
            <span>每周一 {config.weekly_email_time} 发送上周的行业周报邮件给所有管理员</span>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}

export default EmailConfigPage
