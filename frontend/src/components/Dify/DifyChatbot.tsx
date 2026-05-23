import { Bot, Lock } from "lucide-react"
import { Card, CardHeader, CardTitle, CardDescription } from "@/components/ui/card"
import useAuth from "@/hooks/useAuth"

interface DifyChatbotProps {
  workflowId: string
  height?: string
  customInputs?: Record<string, string | number | boolean>
}

// GZIP 压缩 + Base64 编码
async function encodeInput(value: string): Promise<string> {
  const encoder = new TextEncoder()
  const data = encoder.encode(value)
  
  const cs = new CompressionStream('gzip')
  const writer = cs.writable.getWriter()
  writer.write(data)
  writer.close()
  
  const output = await new Response(cs.readable).arrayBuffer()
  const bytes = new Uint8Array(output)
  
  // 转换为 base64
  let binary = ''
  for (let i = 0; i < bytes.length; i++) {
    binary += String.fromCharCode(bytes[i])
  }
  return btoa(binary)
}

export function DifyChatbot({
  workflowId,
  height = "700px",
  customInputs = {},
}: DifyChatbotProps) {
  const { user } = useAuth()
  const difyUrl = import.meta.env.VITE_DIFY_URL || "http://localhost:8080"
  const authToken = localStorage.getItem("access_token") || ""

  // 从用户信息获取用户数据
  const userId = (user as any)?.id ? String((user as any).id) : ""
  const employeeNo = (user as any)?.employee_no || (user as any)?.email?.split("@")[0] || ""
  const employeeName = (user as any)?.full_name || (user as any)?.name || ""
  const userType = (user as any)?.user_type || "employee"

  // 收集需要编码的输入
  const inputs = {
    ...customInputs,
    employee_no: employeeNo,
    employee_name: employeeName,
    user_type: userType,
    authToken: authToken,
  }

  // 构建带编码参数的 URL
  const buildEncodedUrl = async (): Promise<string> => {
    const params = new URLSearchParams()
    
    // 添加用户标识，确保 Dify 会话隔离
    // 使用 user_id 作为 Dify 的 user 参数，不同用户有不同会话
    if (userId) {
      params.append("user", `user-${userId}`)
    }
    
    for (const [key, value] of Object.entries(inputs)) {
      if (value !== undefined && value !== null && value !== '') {
        const encoded = await encodeInput(String(value))
        params.append(key, encoded)
      }
    }
    
    return `${difyUrl}/chatbot/${workflowId}?${params.toString()}`
  }

  // 使用 state 保存编码后的 URL
  const [iframeUrl, setIframeUrl] = React.useState<string>('')

  React.useEffect(() => {
    buildEncodedUrl().then(setIframeUrl)
  }, [workflowId, employeeNo, employeeName, userType, authToken])

  if (!iframeUrl) {
    return (
      <div className="w-full h-full flex items-center justify-center">
        <Bot className="h-8 w-8 animate-pulse text-primary" />
      </div>
    )
  }

  return (
    <div className="w-full h-full">
      <iframe
        src={iframeUrl}
        style={{ width: "100%", height, minHeight: height }}
        frameBorder="0"
        allow="microphone"
        title="AI 工作流"
      />
    </div>
  )
}

import React from "react"

interface DifyWorkflowCardProps {
  workflowId: string
  title: string
  description: string
  userType: "employee" | "customer" | "admin"
  onClick?: () => void
}

export function DifyWorkflowCard({
  title,
  description,
  userType,
  onClick,
}: DifyWorkflowCardProps) {
  return (
    <Card
      className="cursor-pointer transition-all hover:shadow-md hover:border-primary/50"
      onClick={onClick}
    >
      <CardHeader>
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Bot className="h-5 w-5 text-primary" />
            <CardTitle className="text-lg">{title}</CardTitle>
          </div>
          <div className="flex items-center gap-1 text-xs text-muted-foreground">
            <Lock className="h-3 w-3" />
            <span>{userType === "employee" ? "员工" : userType === "customer" ? "客户" : "管理员"}</span>
          </div>
        </div>
        <CardDescription>{description}</CardDescription>
      </CardHeader>
    </Card>
  )
}
