
import { useSuspenseQuery, useMutation, useQueryClient } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { Plus, Search, Pencil, Trash2 } from "lucide-react"
import { Suspense, useEffect, useState } from "react"

import { DataTable } from "@/components/Common/DataTable"
import PendingItems from "@/components/Pending/PendingItems"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { usePageTitle } from "@/routes/_layout"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { toast } from "sonner"

function getDepartmentsQueryOptions() {
  return {
    queryFn: () =>
      fetch(`${import.meta.env.VITE_API_URL}/api/v1/crm/departments`, {
        headers: {
          Authorization: `Bearer ${localStorage.getItem("access_token")}`,
        },
      }).then((res) => res.json()),
    queryKey: ["departments"],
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

export const Route = createFileRoute("/_layout/departments")({
  component: Departments,
  head: () => ({
    meta: [
      {
        title: "部门管理 - FastAPI Cloud",
      },
    ],
  }),
})

const columns = [
  { accessorKey: "id", header: "部门ID" },
  { accessorKey: "name", header: "部门名称" },
  { accessorKey: "level", header: "层级", cell: ({ row }: any) => row.original.level === 0 ? "顶级" : "子级" },
  {
    accessorKey: "parent_name",
    header: "上级部门",
    cell: ({ row }: any) => row.original.parent_name || "-",
  },
  {
    accessorKey: "employee_count",
    header: "部门人数",
    cell: ({ row }: any) => row.original.employee_count ?? 0,
  },
  {
    id: "actions",
    header: "操作",
    cell: ({ row }: any) => <RowActions row={row} />,
  },
]

function RowActions({ row }: { row: any }) {
  const queryClient = useQueryClient()
  const [editOpen, setEditOpen] = useState(false)
  const [deleteOpen, setDeleteOpen] = useState(false)
  const [formData, setFormData] = useState({ name: "", parent_id: "" })

  const deleteMutation = useMutation({
    mutationFn: () =>
      apiRequest(`${import.meta.env.VITE_API_URL}/api/v1/crm/departments/${row.original.id}`, "DELETE"),
    onSuccess: () => {
      toast("删除成功")
      queryClient.invalidateQueries({ queryKey: ["departments"] })
      setDeleteOpen(false)
    },
  })

  const updateMutation = useMutation({
    mutationFn: (data: any) =>
      apiRequest(`${import.meta.env.VITE_API_URL}/api/v1/crm/departments/${row.original.id}`, "PATCH", data),
    onSuccess: () => {
      toast("更新成功")
      queryClient.invalidateQueries({ queryKey: ["departments"] })
      setEditOpen(false)
    },
  })

  const handleEdit = () => {
    setFormData({
      name: row.original.name,
      parent_id: row.original.parent_id ? String(row.original.parent_id) : "",
    })
    setEditOpen(true)
  }

  const handleUpdate = (e: React.FormEvent) => {
    e.preventDefault()
    const data: Record<string, any> = { name: formData.name }
    if (formData.parent_id) {
      data.parent_id = Number(formData.parent_id)
    }
    updateMutation.mutate(data)
  }

  return (
    <div className="flex gap-2">
      <Button variant="ghost" size="icon" onClick={handleEdit}>
        <Pencil className="h-4 w-4" />
      </Button>
      <Button variant="ghost" size="icon" onClick={() => setDeleteOpen(true)}>
        <Trash2 className="h-4 w-4 text-red-500" />
      </Button>

      <Dialog open={deleteOpen} onOpenChange={setDeleteOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>确认删除</DialogTitle>
            <DialogDescription>
              确定要删除部门"{row.original.name}"吗？此操作不可撤销。
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDeleteOpen(false)}>取消</Button>
            <Button variant="destructive" onClick={() => deleteMutation.mutate()}>确认删除</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog open={editOpen} onOpenChange={setEditOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>编辑部门</DialogTitle>
          </DialogHeader>
          <form onSubmit={handleUpdate} className="grid gap-4 py-4">
            <div className="grid grid-cols-4 items-center gap-4">
              <Label htmlFor="edit-name">部门名称</Label>
              <Input id="edit-name" className="col-span-3" value={formData.name} onChange={(e) => setFormData({ ...formData, name: e.target.value })} />
            </div>
            <div className="grid grid-cols-4 items-center gap-4">
              <Label htmlFor="edit-parent">上级部门</Label>
              <Select value={formData.parent_id} onValueChange={(v) => setFormData({ ...formData, parent_id: v })}>
                <SelectTrigger className="col-span-3"><SelectValue placeholder="无（顶级部门）" /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="">无（顶级部门）</SelectItem>
                  <SelectDepartments />
                </SelectContent>
              </Select>
            </div>
            <DialogFooter>
              <Button type="submit">保存</Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  )
}

function SelectDepartments() {
  const { data } = useSuspenseQuery(getDepartmentsQueryOptions())
  return (
    <>
      {(data?.datas?.items || []).map((dept: any) => (
        <SelectItem key={dept.id} value={String(dept.id)}>{dept.name}</SelectItem>
      ))}
    </>
  )
}

function DepartmentsTableContent() {
  const { data } = useSuspenseQuery(getDepartmentsQueryOptions())

  if (!data?.datas?.items || data.datas.items.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center text-center py-12">
        <div className="rounded-full bg-muted p-4 mb-4">
          <Search className="h-8 w-8 text-muted-foreground" />
        </div>
        <h3 className="text-lg font-semibold">暂无部门数据</h3>
        <p className="text-muted-foreground">创建第一个部门开始管理</p>
      </div>
    )
  }

  return <DataTable columns={columns} data={data.datas.items} />
}

function DepartmentsTable() {
  return (
    <Suspense fallback={<PendingItems />}>
      <DepartmentsTableContent />
    </Suspense>
  )
}

function AddDepartment() {
  const queryClient = useQueryClient()
  const [open, setOpen] = useState(false)
  const [formData, setFormData] = useState({ name: "", parent_id: "" })

  const createMutation = useMutation({
    mutationFn: (data: any) =>
      apiRequest(`${import.meta.env.VITE_API_URL}/api/v1/crm/departments`, "POST", data),
    onSuccess: () => {
      toast("部门创建成功")
      queryClient.invalidateQueries({ queryKey: ["departments"] })
      setOpen(false)
      setFormData({ name: "", parent_id: "" })
    },
  })

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    const data: Record<string, any> = { name: formData.name }
    if (formData.parent_id) {
      data.parent_id = Number(formData.parent_id)
    }
    createMutation.mutate(data)
  }

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button>
          <Plus className="mr-2 h-4 w-4" />
          添加部门
        </Button>
      </DialogTrigger>
      <DialogContent className="sm:max-w-[425px]">
        <DialogHeader>
          <DialogTitle>添加部门</DialogTitle>
          <DialogDescription>填写部门信息创建新部门</DialogDescription>
        </DialogHeader>
        <form onSubmit={handleSubmit} className="grid gap-4 py-4">
          <div className="grid grid-cols-4 items-center gap-4">
            <Label htmlFor="name">部门名称</Label>
            <Input id="name" className="col-span-3" placeholder="输入部门名称" value={formData.name} onChange={(e) => setFormData({ ...formData, name: e.target.value })} />
          </div>
          <div className="grid grid-cols-4 items-center gap-4">
            <Label htmlFor="parent_id">上级部门</Label>
            <Select value={formData.parent_id} onValueChange={(v) => setFormData({ ...formData, parent_id: v })}>
              <SelectTrigger className="col-span-3"><SelectValue placeholder="无（顶级部门）" /></SelectTrigger>
              <SelectContent>
                <SelectItem value="">无（顶级部门）</SelectItem>
                <SelectDepartments />
              </SelectContent>
            </Select>
          </div>
          <DialogFooter>
            <Button type="submit">保存</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

function Departments() {
  const { setTitle } = usePageTitle()

  useEffect(() => {
    setTitle("部门管理")
    return () => setTitle("")
  }, [setTitle])

  return (
    <div className="flex flex-col gap-6">
      <div className="flex items-center justify-end">
        <AddDepartment />
      </div>
      <DepartmentsTable />
    </div>
  )
}

export default Departments
