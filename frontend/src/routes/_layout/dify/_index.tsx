import { createFileRoute } from "@tanstack/react-router"
import { useEffect } from "react"

import { DifyChatbot } from "@/components/Dify"
import { getWorkflowsByUserType } from "@/config/dify"
import useAuth from "@/hooks/useAuth"
import { usePageTitle } from "@/routes/_layout"

export const Route = createFileRoute("/_layout/dify/_index")({
  component: DifyIndex,
  head: () => ({
    meta: [
      {
        title: "AI 工作流 - FastAPI Cloud",
      },
    ],
  }),
})

function DifyIndex() {
  const { user } = useAuth()
  const { setTitle } = usePageTitle()

  useEffect(() => {
    setTitle("AI 工作流")
    return () => setTitle("")
  }, [setTitle])

  // 从用户信息获取 user_type，默认 employee
  const userType = (user as any)?.user_type || "employee"
  const workflows = getWorkflowsByUserType(userType)

  // 获取第一个工作流直接展示
  const currentWorkflow = workflows[0]

  return (
    <div className="w-full h-full p-6">
      {currentWorkflow ? (
        <DifyChatbot
          workflowId={currentWorkflow.id}
          height="calc(100vh - 140px)"
        />
      ) : (
        <div className="flex items-center justify-center h-full text-muted-foreground">
          <p>您没有可用的工作流，请联系管理员。</p>
        </div>
      )}
    </div>
  )
}

export default DifyIndex
