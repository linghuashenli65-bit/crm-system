import { createFileRoute, Outlet, redirect } from "@tanstack/react-router"
import { createContext, useContext, useState } from "react"

import AppSidebar from "@/components/Sidebar/AppSidebar"
import {
  SidebarInset,
  SidebarProvider,
  SidebarTrigger,
} from "@/components/ui/sidebar"
import { isLoggedIn } from "@/hooks/useAuth"

// 创建页面标题 Context
interface PageTitleContextType {
  title: string
  setTitle: (title: string) => void
}

const PageTitleContext = createContext<PageTitleContextType>({
  title: "",
  setTitle: () => {},
})

export const usePageTitle = () => useContext(PageTitleContext)

export const Route = createFileRoute("/_layout")({
  component: Layout,
  beforeLoad: async () => {
    if (!isLoggedIn()) {
      throw redirect({
        to: "/login",
      })
    }
  },
})

function Layout() {
  const [title, setTitle] = useState("")

  return (
    <PageTitleContext.Provider value={{ title, setTitle }}>
      <SidebarProvider>
        <AppSidebar />
        <SidebarInset>
          <header className="sticky top-0 z-10 flex h-16 shrink-0 items-center gap-2 border-b px-4">
            <SidebarTrigger className="-ml-1 text-muted-foreground" />
            {title && (
              <h1 className="text-lg font-semibold ml-2">{title}</h1>
            )}
          </header>
          <main className="flex-1 p-6 md:p-8">
            <div className="mx-auto max-w-7xl">
              <Outlet />
            </div>
          </main>
        </SidebarInset>
      </SidebarProvider>
    </PageTitleContext.Provider>
  )
}

export default Layout
