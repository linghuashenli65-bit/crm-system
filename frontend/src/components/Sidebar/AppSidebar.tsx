import { Bot, Building2, Building, Home, Users, FileText, ClipboardList } from "lucide-react"

import { SidebarAppearance } from "@/components/Common/Appearance"
import { Logo } from "@/components/Common/Logo"
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarHeader,
} from "@/components/ui/sidebar"
import useAuth from "@/hooks/useAuth"
import { type Item, Main } from "./Main"
import { User } from "./User"

// 根据用户类型过滤菜单项
function getMenuItems(userType?: string, isSuperuser?: boolean): Item[] {
  // 管理员可见菜单
  if (isSuperuser || userType === "admin") {
    return [
      { icon: Home, title: "首页", path: "/" },
      { icon: Bot, title: "AI 工作流", path: "/dify" },
      { icon: Building2, title: "客户管理", path: "/customers" },
      { icon: Users, title: "员工管理", path: "/employees" },
      { icon: Building, title: "部门管理", path: "/departments" },
      { icon: ClipboardList, title: "报告管理", path: "/admin-reports" },
    ]
  }

  // 员工可见菜单（首页、AI工作流、客户管理、工作日报）
  if (userType === "employee") {
    return [
      { icon: Home, title: "首页", path: "/" },
      { icon: Bot, title: "AI 工作流", path: "/dify" },
      { icon: Building2, title: "客户管理", path: "/customers" },
      { icon: FileText, title: "工作日报", path: "/reports" },
    ]
  }

  // 客户只可见AI工作流
  return [
    { icon: Bot, title: "AI 工作流", path: "/dify" },
  ]
}

export function AppSidebar() {
  const { user: currentUser } = useAuth()

  const menuItems = getMenuItems(currentUser?.user_type, currentUser?.is_superuser)

  return (
    <Sidebar collapsible="icon">
      <SidebarHeader className="px-4 py-6 group-data-[collapsible=icon]:px-0 group-data-[collapsible=icon]:items-center">
        <Logo variant="responsive" />
      </SidebarHeader>
      <SidebarContent>
        <Main items={menuItems} />
      </SidebarContent>
      <SidebarFooter>
        <SidebarAppearance />
        <User user={currentUser} />
      </SidebarFooter>
    </Sidebar>
  )
}

export default AppSidebar
