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

function getEmployeesQueryOptions() {
  return {
    queryFn: () =>
      fetch(`${import.meta.env.VITE_API_URL}/api/v1/crm/employees`, {
        headers: {
          Authorization: `Bearer ${localStorage.getItem("access_token")}`,
        },
      }).then((res) => res.json()),
    queryKey: ["employees"],
  }
}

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

export const Route = createFileRoute("/_layout/employees")({
  component: Employees,
  head: () => ({
    meta: [
      {
        title: "员工管理 - FastAPI Cloud",
      },
    ],
  }),
})

const columns = [
  { accessorKey: "employee_no", header: "工号" },
  { accessorKey: "name", header: "姓名" },
  { accessorKey: "department_name", header: "部门" },
  { accessorKey: "position", header: "职位" },
  { accessorKey: "phone", header: "电话" },
  { accessorKey: "email", header: "邮箱" },
  { accessorKey: "status", header: "状态", cell: ({ row }: any) => {
    const statusMap: Record<number, string> = { 1: "在职", 2: "离职", 3: "试用" }
    return statusMap[row.original.status] || "未知"
  }},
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
  const [formData, setFormData] = useState<Record<string, string>>({})

  const { data: departmentsData } = useSuspenseQuery(getDepartmentsQueryOptions())

  const deleteMutation = useMutation({
    mutationFn: async () => {
      const res = await fetch(`${import.meta.env.VITE_API_URL}/api/v1/crm/employees/${row.original.id}`, {
        method: "DELETE",
        headers: {
          Authorization: `Bearer ${localStorage.getItem("access_token")}`,
        },
      })
      if (!res.ok) {
        const error = await res.json()
        throw new Error(error.detail || "删除失败")
      }
      return res.json()
    },
    onError: (error: Error) => {
      toast.error(error.message)
    },
    onSuccess: () => {
      toast("删除成功")
      queryClient.invalidateQueries({ queryKey: ["employees"] })
      setDeleteOpen(false)
    },
  })

  const updateMutation = useMutation({
    mutationFn: async (data: any) => {
      const res = await fetch(`${import.meta.env.VITE_API_URL}/api/v1/crm/employees/${row.original.id}`, {
        method: "PATCH",
        headers: {
          Authorization: `Bearer ${localStorage.getItem("access_token")}`,
          "Content-Type": "application/json",
        },
        body: JSON.stringify(data),
      })
      if (!res.ok) {
        const error = await res.json()
        throw new Error(error.detail || "更新失败")
      }
      return res.json()
    },
    onError: (error: Error) => {
      toast.error(error.message)
    },
    onSuccess: () => {
      toast("更新成功")
      queryClient.invalidateQueries({ queryKey: ["employees"] })
      setEditOpen(false)
    },
  })

  const handleEdit = () => {
    setFormData({
      name: String(row.original.name || ""),
      position: String(row.original.position || ""),
      phone: String(row.original.phone || ""),
      email: String(row.original.email || ""),
      department_id: String(row.original.department_id || ""),
    })
    setEditOpen(true)
  }

  const handleUpdate = (e: React.FormEvent) => {
    e.preventDefault()
    const data: Record<string, any> = {}
    Object.entries(formData).forEach(([key, value]) => {
      if (value) {
        data[key] = key === "department_id" ? Number(value) : value
      }
    })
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
              确定要删除员工"{row.original.name}"吗？此操作不可撤销。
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
            <DialogTitle>编辑员工</DialogTitle>
          </DialogHeader>
          <form onSubmit={handleUpdate} className="grid gap-4 py-4">
            <div className="grid grid-cols-4 items-center gap-4">
              <Label htmlFor="edit-name">姓名</Label>
              <Input id="edit-name" className="col-span-3" value={formData.name || ""} onChange={(e) => setFormData({ ...formData, name: e.target.value })} />
            </div>
            <div className="grid grid-cols-4 items-center gap-4">
              <Label htmlFor="edit-position">职位</Label>
              <Input id="edit-position" className="col-span-3" value={formData.position || ""} onChange={(e) => setFormData({ ...formData, position: e.target.value })} />
            </div>
            <div className="grid grid-cols-4 items-center gap-4">
              <Label htmlFor="edit-phone">电话</Label>
              <Input id="edit-phone" className="col-span-3" value={formData.phone || ""} onChange={(e) => setFormData({ ...formData, phone: e.target.value })} />
            </div>
            <div className="grid grid-cols-4 items-center gap-4">
              <Label htmlFor="edit-email">邮箱</Label>
              <Input id="edit-email" className="col-span-3" value={formData.email || ""} onChange={(e) => setFormData({ ...formData, email: e.target.value })} />
            </div>
            <div className="grid grid-cols-4 items-center gap-4">
              <Label htmlFor="edit-dept">部门</Label>
              <Select value={formData.department_id} onValueChange={(v) => setFormData({ ...formData, department_id: v })}>
                <SelectTrigger className="col-span-3"><SelectValue placeholder="选择部门" /></SelectTrigger>
                <SelectContent>
                  {(departmentsData?.datas?.items || []).map((dept: any) => (
                    <SelectItem key={dept.id} value={String(dept.id)}>{dept.name}</SelectItem>
                  ))}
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

function EmployeesTableContent() {
  const { data } = useSuspenseQuery(getEmployeesQueryOptions())

  if (!data?.datas?.items || data.datas.items.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center text-center py-12">
        <div className="rounded-full bg-muted p-4 mb-4">
          <Search className="h-8 w-8 text-muted-foreground" />
        </div>
        <h3 className="text-lg font-semibold">暂无员工数据</h3>
        <p className="text-muted-foreground">创建第一个员工开始管理</p>
      </div>
    )
  }

  return <DataTable columns={columns} data={data.datas.items} />
}

function EmployeesTable() {
  return (
    <Suspense fallback={<PendingItems />}>
      <EmployeesTableContent />
    </Suspense>
  )
}

function AddEmployee() {
  const queryClient = useQueryClient()
  const [open, setOpen] = useState(false)
  const { data: departmentsData } = useSuspenseQuery(getDepartmentsQueryOptions())
  const [formData, setFormData] = useState({
    employee_no: "",
    name: "",
    position: "",
    department_id: "",
    phone: "",
    email: "",
  })

  const createMutation = useMutation({
    mutationFn: (data: any) =>
      apiRequest(`${import.meta.env.VITE_API_URL}/api/v1/crm/employees`, "POST", data),
    onSuccess: () => {
      toast("员工创建成功")
      queryClient.invalidateQueries({ queryKey: ["employees"] })
      setOpen(false)
      setFormData({ employee_no: "", name: "", position: "", department_id: "", phone: "", email: "" })
    },
  })

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    createMutation.mutate({
      ...formData,
      department_id: Number(formData.department_id),
    })
  }

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button>
          <Plus className="mr-2 h-4 w-4" />
          添加员工
        </Button>
      </DialogTrigger>
      <DialogContent className="sm:max-w-[425px]">
        <DialogHeader>
          <DialogTitle>添加员工</DialogTitle>
          <DialogDescription>填写员工信息创建新员工账号</DialogDescription>
        </DialogHeader>
        <form onSubmit={handleSubmit} className="grid gap-4 py-4">
          <div className="grid grid-cols-4 items-center gap-4">
            <Label htmlFor="employee_no">工号</Label>
            <Input id="employee_no" className="col-span-3" placeholder="EMP-001" value={formData.employee_no} onChange={(e) => setFormData({ ...formData, employee_no: e.target.value })} />
          </div>
          <div className="grid grid-cols-4 items-center gap-4">
            <Label htmlFor="name">姓名</Label>
            <Input id="name" className="col-span-3" placeholder="输入员工姓名" value={formData.name} onChange={(e) => setFormData({ ...formData, name: e.target.value })} />
          </div>
          <div className="grid grid-cols-4 items-center gap-4">
            <Label htmlFor="position">职位</Label>
            <Input id="position" className="col-span-3" placeholder="输入职位" value={formData.position} onChange={(e) => setFormData({ ...formData, position: e.target.value })} />
          </div>
          <div className="grid grid-cols-4 items-center gap-4">
            <Label htmlFor="department_id">部门</Label>
            <Select value={formData.department_id} onValueChange={(v) => setFormData({ ...formData, department_id: v })}>
              <SelectTrigger className="col-span-3"><SelectValue placeholder="选择部门" /></SelectTrigger>
              <SelectContent>
                {(departmentsData?.datas?.items || []).map((dept: any) => (
                  <SelectItem key={dept.id} value={String(dept.id)}>{dept.name}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="grid grid-cols-4 items-center gap-4">
            <Label htmlFor="phone">电话</Label>
            <Input id="phone" className="col-span-3" placeholder="手机号" value={formData.phone} onChange={(e) => setFormData({ ...formData, phone: e.target.value })} />
          </div>
          <div className="grid grid-cols-4 items-center gap-4">
            <Label htmlFor="email">邮箱</Label>
            <Input id="email" className="col-span-3" placeholder="邮箱" value={formData.email} onChange={(e) => setFormData({ ...formData, email: e.target.value })} />
          </div>
          <DialogFooter>
            <Button type="submit">保存</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

function Employees() {
  const { setTitle } = usePageTitle()

  useEffect(() => {
    setTitle("员工管理")
    return () => setTitle("")
  }, [setTitle])

  return (
    <div className="flex flex-col gap-6">
      <div className="flex items-center justify-end">
        <AddEmployee />
      </div>
      <EmployeesTable />
    </div>
  )
}

export default Employees
