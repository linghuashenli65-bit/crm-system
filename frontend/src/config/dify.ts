// Dify 工作流配置
// 根据不同用户类型配置可见的工作流

export interface DifyWorkflow {
  id: string
  name: string
  description: string
  userType: "employee" | "customer" | "admin"
}

// Dify 工作流列表 - 配置每个工作流的 ID、名称和可见用户类型
// ⭐ 请将下面的 ID 替换为真实的 Dify 工作流 ID
export const difyWorkflows: DifyWorkflow[] = [
  {
    id: "uMCrbV38Wqc5TLdP", // ⭐ 替换为客户的 Dify 工作流 ID
    name: "客户助手",
    description: "客户服务咨询与支持",
    userType: "customer",
  },
  {
    id: "77z7m7eifWqDG03x",
    name: "员工助手",
    description: "员工日常工作辅助",
    userType: "employee",
  },
  {
    id: "CCy95g67SoAuxuLR", // 管理员工作流
    name: "管理助手",
    description: "管理决策支持",
    userType: "admin",
  },
]

// 根据用户类型获取可见的工作流
export function getWorkflowsByUserType(userType: string): DifyWorkflow[] {
  // 每个用户类型只能看到自己的工作流
  return difyWorkflows.filter((w) => w.userType === userType)
}
