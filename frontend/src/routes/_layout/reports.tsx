import { createFileRoute } from "@tanstack/react-router"
import { useEffect } from "react"

import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import ReportList from "@/components/Reports/ReportList"
import WriteReport from "@/components/Reports/WriteReport"
import { usePageTitle } from "@/routes/_layout"

export const Route = createFileRoute("/_layout/reports")({
  component: Reports,
  head: () => ({
    meta: [
      {
        title: "工作日报 - FastAPI Cloud",
      },
    ],
  }),
})

function Reports() {
  const { setTitle } = usePageTitle()

  useEffect(() => {
    setTitle("工作日报")
    return () => setTitle("")
  }, [setTitle])

  return (
    <div className="flex flex-col gap-6">
      <Tabs defaultValue="write">
        <TabsList>
          <TabsTrigger value="write">写日报</TabsTrigger>
          <TabsTrigger value="list">日报列表</TabsTrigger>
        </TabsList>
        <TabsContent value="write" className="mt-6">
          <WriteReport />
        </TabsContent>
        <TabsContent value="list" className="mt-6">
          <ReportList />
        </TabsContent>
      </Tabs>
    </div>
  )
}

export default Reports
