    import { useSuspenseQuery, useMutation, useQueryClient } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { Plus, Search, Pencil, Trash2, ArrowRight, Eye } from "lucide-react"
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
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { usePageTitle } from "@/routes/_layout"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { toast } from "sonner"

function getPotentialUsersQueryOptions() {
  return {
    queryFn: () =>
      fetch(`${import.meta.env.VITE_API_URL}/api/v1/crm/users/potential`, {
        headers: {
          Authorization: `Bearer ${localStorage.getItem("access_token")}`,
        },
      }).then((res) => res.json()),
    queryKey: ["potential-users"],
  }
}

function getIntendedUsersQueryOptions() {
  return {
    queryFn: () =>
      fetch(`${import.meta.env.VITE_API_URL}/api/v1/crm/users/intended`, {
        headers: {
          Authorization: `Bearer ${localStorage.getItem("access_token")}`,
        },
      }).then((res) => res.json()),
    queryKey: ["intended-users"],
  }
}

function getCustomersQueryOptions() {
  return {
    queryFn: () =>
      fetch(`${import.meta.env.VITE_API_URL}/api/v1/crm/customers`, {
        headers: {
          Authorization: `Bearer ${localStorage.getItem("access_token")}`,
        },
      }).then((res) => res.json()),
    queryKey: ["customers"],
  }
}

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

function getUserInfoQueryOptions() {
  return {
    queryFn: () =>
      fetch(`${import.meta.env.VITE_API_URL}/api/v1/users/me`, {
        headers: {
          Authorization: `Bearer ${localStorage.getItem("access_token")}`,
        },
      }).then((res) => res.json()),
    queryKey: ["user-info"],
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

export const Route = createFileRoute("/_layout/customers")({
  component: Customers,
  head: () => ({
    meta: [
      {
        title: "客户管理 - FastAPI Cloud",
      },
    ],
  }),
})

const potentialColumns = [
  { accessorKey: "name", header: "姓名" },
  { accessorKey: "contact_info", header: "联系方式" },
  { accessorKey: "source_content", header: "用户信息",
    cell: ({ row }: any) => <UserInfoCell sourceContent={row.original.source_content} /> },
  { accessorKey: "matched_project", header: "匹配项目" },
  { accessorKey: "potential_score", header: "研判分数" },
  { accessorKey: "is_potential", header: "是否符合画像",
    cell: ({ row }: any) => (row.original.is_potential ? "是" : "否") },
  {
    id: "actions",
    header: "操作",
    cell: ({ row }: any) => <RowActions row={row} type="potential" />,
  },
]

function UserInfoCell({ sourceContent }: { sourceContent: string }) {
  const [open, setOpen] = useState(false)

  return (
    <>
      <Button variant="ghost" size="icon" onClick={() => setOpen(true)}>
        <Eye className="h-4 w-4" />
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="sm:max-w-[500px]">
          <DialogHeader>
            <DialogTitle>用户信息详情</DialogTitle>
          </DialogHeader>
          <div className="py-4">
            <p className="whitespace-pre-wrap text-sm text-muted-foreground">{sourceContent || "暂无信息"}</p>
          </div>
        </DialogContent>
      </Dialog>
    </>
  )
}

const intendedColumns = [
  { accessorKey: "name", header: "姓名" },
  { accessorKey: "contact_info", header: "联系方式" },
  { accessorKey: "responsible_emp_name", header: "对接员工" },
  { accessorKey: "intention_level", header: "意向等级" },
  { accessorKey: "intention_desc", header: "跟进记录" },
  { accessorKey: "status", header: "状态" },
  {
    id: "actions",
    header: "操作",
    cell: ({ row }: any) => <RowActions row={row} type="intended" />,
  },
]

const customerColumns = [
  { accessorKey: "customer_no", header: "客户编号" },
  { accessorKey: "name", header: "客户名称" },
  { accessorKey: "contact_info", header: "联系方式" },
  { accessorKey: "responsible_emp_name", header: "对接员工" },
  { accessorKey: "project_type", header: "项目类型" },
  { accessorKey: "contract_date", header: "合同日期" },
  { accessorKey: "contract_amount", header: "合同金额" },
  { accessorKey: "status", header: "状态" },
  {
    id: "actions",
    header: "操作",
    cell: ({ row }: any) => <RowActions row={row} type="customer" />,
  },
]

function RowActions({ row, type }: { row: any; type: "potential" | "intended" | "customer" }) {
  const queryClient = useQueryClient()
  const [editOpen, setEditOpen] = useState(false)
  const [convertOpen, setConvertOpen] = useState(false)
  const [deleteOpen, setDeleteOpen] = useState(false)
  const [formData, setFormData] = useState<Record<string, string>>({})
  const [currentEmployee, setCurrentEmployee] = useState<any>(null)
  const [selectedEmployeeId, setSelectedEmployeeId] = useState<number | null>(null)

  const { data: employeesData } = useSuspenseQuery(getEmployeesQueryOptions())
  const { data: userData } = useSuspenseQuery(getUserInfoQueryOptions())

  // 判断当前用户是否为管理员
  const isAdmin = userData?.datas?.is_superuser === true

  // 当打开转化弹窗或数据加载完成时，设置当前员工的员工编号
  useEffect(() => {
    if (userData?.datas && employeesData?.datas?.items) {
      // 管理员默认不选择员工，等待用户在下拉框中选择
      if (isAdmin) {
        setCurrentEmployee(null)
        return
      }
      
      const empNo = userData.datas.employee_no
      if (empNo) {
        const emp = employeesData.datas.items.find((e: any) => e.employee_no === empNo)
        setCurrentEmployee(emp || null)
        // 员工登录时，自动设置选中的员工ID
        if (emp) {
          setSelectedEmployeeId(emp.id)
        }
      } else {
        // 用户没有员工编号，设置为null
        setCurrentEmployee(null)
      }
    }
  }, [userData, employeesData, isAdmin])

  const deleteMutation = useMutation({
    mutationFn: () => {
      const endpoints: Record<string, string> = {
        potential: `/api/v1/crm/users/potential/${row.original.id}`,
        intended: `/api/v1/crm/users/intended/${row.original.id}`,
        customer: `/api/v1/crm/customers/${row.original.id}`,
      }
      return apiRequest(`${import.meta.env.VITE_API_URL}${endpoints[type]}`, "DELETE")
    },
    onSuccess: () => {
      toast("删除成功")
      queryClient.invalidateQueries({ queryKey: [`${type}-users`] })
      queryClient.invalidateQueries({ queryKey: ["customers"] })
      setDeleteOpen(false)
    },
  })

  const convertMutation = useMutation({
    mutationFn: (data: any) => {
      if (type === "potential") {
        return apiRequest(`${import.meta.env.VITE_API_URL}/api/v1/crm/users/potential/${row.original.id}/convert`, "POST", data)
      } else if (type === "intended") {
        return apiRequest(`${import.meta.env.VITE_API_URL}/api/v1/crm/users/intended/${row.original.id}/convert`, "POST", data)
      }
      return Promise.reject()
    },
    onSuccess: () => {
      toast("转化成功")
      queryClient.invalidateQueries({ queryKey: ["potential-users"] })
      queryClient.invalidateQueries({ queryKey: ["intended-users"] })
      queryClient.invalidateQueries({ queryKey: ["customers"] })
      setConvertOpen(false)
    },
  })

  const updateMutation = useMutation({
    mutationFn: (data: any) => {
      const endpoints: Record<string, string> = {
        potential: `/api/v1/crm/users/potential/${row.original.id}`,
        intended: `/api/v1/crm/users/intended/${row.original.id}`,
        customer: `/api/v1/crm/customers/${row.original.id}`,
      }
      return apiRequest(`${import.meta.env.VITE_API_URL}${endpoints[type]}`, "PATCH", data)
    },
    onSuccess: () => {
      toast("更新成功")
      queryClient.invalidateQueries({ queryKey: [`${type}-users`] })
      queryClient.invalidateQueries({ queryKey: ["customers"] })
      setEditOpen(false)
    },
  })

  const handleEdit = () => {
    const fields: Record<string, string[]> = {
      potential: ["name", "contact_info", "source_content", "matched_project", "potential_score"],
      intended: ["name", "contact_info", "intention_level", "intention_desc", "status"],
      customer: ["customer_no", "name", "contact_info", "project_type", "contract_amount"],
    }
    const initial: Record<string, string> = {}
    fields[type].forEach((key) => {
      initial[key] = String(row.original[key] ?? "")
    })
    setFormData(initial)
    setEditOpen(true)
  }

  const handleConvert = (e: React.FormEvent) => {
    e.preventDefault()
    
    // 确定要使用的员工ID
    let responsibleEmpId: number | null = null
    
    if (isAdmin) {
      // 管理员使用下拉框选择的员工ID
      if (!selectedEmployeeId) {
        toast.error("请选择负责员工")
        return
      }
      responsibleEmpId = selectedEmployeeId
    } else {
      // 员工使用当前自动获取的员工ID
      if (!currentEmployee) {
        toast.error("无法获取当前员工信息")
        return
      }
      responsibleEmpId = currentEmployee.id
    }

    if (type === "potential") {
      convertMutation.mutate({
        responsible_emp_id: responsibleEmpId,
        project_type: formData.project_type || row.original.matched_project,
        intention_level: formData.intention_level || "medium",
        intention_desc: formData.intention_desc,
      })
    } else if (type === "intended") {
      const today = new Date().toISOString().split("T")[0]
      convertMutation.mutate({
        customer_no: formData.customer_no || `CUST-${Date.now()}`,
        responsible_emp_id: responsibleEmpId,
        contract_date: formData.contract_date || today,
        contract_amount: Number(formData.contract_amount) || 0,
      })
    }
  }

  const handleUpdate = (e: React.FormEvent) => {
    e.preventDefault()
    const data: Record<string, any> = {}
    Object.entries(formData).forEach(([key, value]) => {
      if (value) data[key] = isNaN(Number(value)) ? value : Number(value)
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

      {/* Delete Confirmation Dialog */}
      <Dialog open={deleteOpen} onOpenChange={setDeleteOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>确认删除</DialogTitle>
            <DialogDescription>
              确定要删除{type === "potential" ? "潜在用户" : type === "intended" ? "意向用户" : "客户"}"{row.original.name}"吗？此操作不可撤销。
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDeleteOpen(false)}>取消</Button>
            <Button variant="destructive" onClick={() => deleteMutation.mutate()}>确认删除</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
      {type !== "customer" && (
        <Button variant="ghost" size="icon" onClick={() => setConvertOpen(true)}>
          <ArrowRight className="h-4 w-4 text-green-500" />
        </Button>
      )}

      {/* Edit Dialog */}
      <Dialog open={editOpen} onOpenChange={setEditOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>编辑{type === "potential" ? "潜在用户" : type === "intended" ? "意向用户" : "客户"}</DialogTitle>
          </DialogHeader>
          <form onSubmit={handleUpdate} className="grid gap-4 py-4">
            {type === "potential" && (
              <>
                <div className="grid grid-cols-4 items-center gap-4">
                  <Label htmlFor="edit-name">姓名</Label>
                  <Input id="edit-name" className="col-span-3" value={formData.name || ""} onChange={(e) => setFormData({ ...formData, name: e.target.value })} />
                </div>
                <div className="grid grid-cols-4 items-center gap-4">
                  <Label htmlFor="edit-contact">联系方式</Label>
                  <Input id="edit-contact" className="col-span-3" value={formData.contact_info || ""} onChange={(e) => setFormData({ ...formData, contact_info: e.target.value })} />
                </div>
                <div className="grid grid-cols-4 items-center gap-4">
                  <Label htmlFor="edit-matched">匹配项目</Label>
                  <Select value={formData.matched_project} onValueChange={(v) => setFormData({ ...formData, matched_project: v })}>
                    <SelectTrigger className="col-span-3"><SelectValue /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="singapore">新加坡</SelectItem>
                      <SelectItem value="germany">德国</SelectItem>
                      <SelectItem value="none">无</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </>
            )}
            {type === "intended" && (
              <>
                <div className="grid grid-cols-4 items-center gap-4">
                  <Label htmlFor="edit-name">姓名</Label>
                  <Input id="edit-name" className="col-span-3" value={formData.name || ""} onChange={(e) => setFormData({ ...formData, name: e.target.value })} />
                </div>
                <div className="grid grid-cols-4 items-center gap-4">
                  <Label htmlFor="edit-contact">联系方式</Label>
                  <Input id="edit-contact" className="col-span-3" value={formData.contact_info || ""} onChange={(e) => setFormData({ ...formData, contact_info: e.target.value })} />
                </div>
                <div className="grid grid-cols-4 items-center gap-4">
                  <Label htmlFor="edit-level">意向等级</Label>
                  <Select value={formData.intention_level} onValueChange={(v) => setFormData({ ...formData, intention_level: v })}>
                    <SelectTrigger className="col-span-3"><SelectValue /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="high">高</SelectItem>
                      <SelectItem value="medium">中</SelectItem>
                      <SelectItem value="low">低</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <div className="grid grid-cols-4 items-center gap-4">
                  <Label htmlFor="edit-desc">跟进记录</Label>
                  <Input id="edit-desc" className="col-span-3" value={formData.intention_desc || ""} onChange={(e) => setFormData({ ...formData, intention_desc: e.target.value })} />
                </div>
                <div className="grid grid-cols-4 items-center gap-4">
                  <Label htmlFor="edit-status">状态</Label>
                  <Select value={formData.status} onValueChange={(v) => setFormData({ ...formData, status: v })}>
                    <SelectTrigger className="col-span-3"><SelectValue /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="active">活跃</SelectItem>
                      <SelectItem value="converted">已转化</SelectItem>
                      <SelectItem value="lost">已流失</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </>
            )}
            {type === "customer" && (
              <>
                <div className="grid grid-cols-4 items-center gap-4">
                  <Label htmlFor="edit-name">客户名称</Label>
                  <Input id="edit-name" className="col-span-3" value={formData.name || ""} onChange={(e) => setFormData({ ...formData, name: e.target.value })} />
                </div>
                <div className="grid grid-cols-4 items-center gap-4">
                  <Label htmlFor="edit-amount">合同金额</Label>
                  <Input id="edit-amount" type="number" className="col-span-3" value={formData.contract_amount || ""} onChange={(e) => setFormData({ ...formData, contract_amount: e.target.value })} />
                </div>
              </>
            )}
            <DialogFooter>
              <Button type="submit">保存</Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* Convert Dialog */}
      <Dialog open={convertOpen} onOpenChange={setConvertOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{type === "potential" ? "转化为意向用户" : "转化为客户"}</DialogTitle>
            <DialogDescription>将{type === "potential" ? "潜在用户" : "意向用户"}转化{type === "potential" ? "为意向用户" : "为客户"}，原记录将被软删除</DialogDescription>
          </DialogHeader>
          <form onSubmit={handleConvert} className="grid gap-4 py-4">
            <div className="grid grid-cols-4 items-center gap-4">
              <Label htmlFor="convert-emp">员工编号</Label>
              {isAdmin ? (
                // 管理员显示下拉框选择员工
                <Select value={selectedEmployeeId?.toString() || ""} onValueChange={(v) => setSelectedEmployeeId(Number(v))}>
                  <SelectTrigger className="col-span-3">
                    <SelectValue placeholder="请选择负责员工" />
                  </SelectTrigger>
                  <SelectContent>
                    {employeesData?.datas?.items?.map((emp: any) => (
                      <SelectItem key={emp.id} value={emp.id.toString()}>
                        {emp.employee_no} - {emp.name}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              ) : (
                // 员工显示只读信息
                <Input
                  id="convert-emp"
                  className="col-span-3"
                  value={currentEmployee ? `${currentEmployee.employee_no} - ${currentEmployee.name}` : (userData?.datas?.employee_no ? "未找到匹配员工" : "当前用户未绑定员工编号")}
                  disabled
                  readOnly
                />
              )}
            </div>
            {type === "potential" && (
              <>
                <div className="grid grid-cols-4 items-center gap-4">
                  <Label htmlFor="convert-project">项目类型</Label>
                  <Select value={formData.project_type || row.original.matched_project} onValueChange={(v) => setFormData({ ...formData, project_type: v })}>
                    <SelectTrigger className="col-span-3"><SelectValue /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="singapore">新加坡</SelectItem>
                      <SelectItem value="germany">德国</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <div className="grid grid-cols-4 items-center gap-4">
                  <Label htmlFor="convert-level">意向等级</Label>
                  <Select value={formData.intention_level || "medium"} onValueChange={(v) => setFormData({ ...formData, intention_level: v })}>
                    <SelectTrigger className="col-span-3"><SelectValue /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="high">高</SelectItem>
                      <SelectItem value="medium">中</SelectItem>
                      <SelectItem value="low">低</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <div className="grid grid-cols-4 items-center gap-4">
                  <Label htmlFor="convert-desc">跟进记录</Label>
                  <Input id="convert-desc" className="col-span-3" placeholder="初始跟进记录" onChange={(e) => setFormData({ ...formData, intention_desc: e.target.value })} />
                </div>
              </>
            )}
            {type === "intended" && (
              <>
                <div className="grid grid-cols-4 items-center gap-4">
                  <Label htmlFor="convert-no">客户编号</Label>
                  <Input id="convert-no" className="col-span-3" placeholder="自动生成" onChange={(e) => setFormData({ ...formData, customer_no: e.target.value })} />
                </div>
                <div className="grid grid-cols-4 items-center gap-4">
                  <Label htmlFor="convert-date">合同日期</Label>
                  <Input id="convert-date" type="date" className="col-span-3" defaultValue={new Date().toISOString().split("T")[0]} onChange={(e) => setFormData({ ...formData, contract_date: e.target.value })} />
                </div>
                <div className="grid grid-cols-4 items-center gap-4">
                  <Label htmlFor="convert-amount">合同金额</Label>
                  <Input id="convert-amount" type="number" className="col-span-3" placeholder="0" onChange={(e) => setFormData({ ...formData, contract_amount: e.target.value })} />
                </div>
              </>
            )}
            <DialogFooter>
              <Button type="submit">确认转化</Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  )
}

function PotentialUsersContent() {
  const { data } = useSuspenseQuery(getPotentialUsersQueryOptions())

  if (!data?.datas?.items || data.datas.items.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center text-center py-12">
        <div className="rounded-full bg-muted p-4 mb-4">
          <Search className="h-8 w-8 text-muted-foreground" />
        </div>
        <h3 className="text-lg font-semibold">暂无潜在用户</h3>
        <p className="text-muted-foreground">添加潜在客户开始</p>
      </div>
    )
  }

  return <DataTable columns={potentialColumns} data={data.datas.items} />
}

function IntendedUsersContent() {
  const { data } = useSuspenseQuery(getIntendedUsersQueryOptions())

  if (!data?.datas?.items || data.datas.items.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center text-center py-12">
        <div className="rounded-full bg-muted p-4 mb-4">
          <Search className="h-8 w-8 text-muted-foreground" />
        </div>
        <h3 className="text-lg font-semibold">暂无意向用户</h3>
        <p className="text-muted-foreground">从潜在用户转化开始</p>
      </div>
    )
  }

  return <DataTable columns={intendedColumns} data={data.datas.items} />
}

function CustomersTableContent() {
  const { data } = useSuspenseQuery(getCustomersQueryOptions())

  if (!data?.datas?.items || data.datas.items.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center text-center py-12">
        <div className="rounded-full bg-muted p-4 mb-4">
          <Search className="h-8 w-8 text-muted-foreground" />
        </div>
        <h3 className="text-lg font-semibold">暂无客户数据</h3>
        <p className="text-muted-foreground">创建第一个客户开始管理</p>
      </div>
    )
  }

  return <DataTable columns={customerColumns} data={data.datas.items} />
}

function AddCustomer() {
  return (
    <Dialog>
      <DialogTrigger asChild>
        <Button>
          <Plus className="mr-2 h-4 w-4" />
          添加客户
        </Button>
      </DialogTrigger>
      <DialogContent className="sm:max-w-[425px]">
        <DialogHeader>
          <DialogTitle>添加客户</DialogTitle>
          <DialogDescription>填写客户信息创建新客户记录</DialogDescription>
        </DialogHeader>
        <div className="grid gap-4 py-4">
          <div className="grid grid-cols-4 items-center gap-4">
            <Label htmlFor="customer_no">客户编号</Label>
            <Input id="customer_no" className="col-span-3" placeholder="CUST-001" />
          </div>
          <div className="grid grid-cols-4 items-center gap-4">
            <Label htmlFor="name">客户名称</Label>
            <Input id="name" className="col-span-3" placeholder="输入客户名称" />
          </div>
          <div className="grid grid-cols-4 items-center gap-4">
            <Label htmlFor="contact_info">联系方式</Label>
            <Input id="contact_info" className="col-span-3" placeholder="电话/邮箱" />
          </div>
        </div>
        <DialogFooter>
          <Button type="submit">保存</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function Customers() {
  const { setTitle } = usePageTitle()

  useEffect(() => {
    setTitle("客户管理")
    return () => setTitle("")
  }, [setTitle])

  return (
    <div className="flex flex-col gap-4 h-full">
      <Tabs defaultValue="potential" className="flex-1">
        <div className="flex items-center justify-between">
          <TabsList>
            <TabsTrigger value="potential">潜在用户</TabsTrigger>
            <TabsTrigger value="intended">意向用户</TabsTrigger>
            <TabsTrigger value="customer">已签订客户</TabsTrigger>
          </TabsList>
          <AddCustomer />
        </div>
        <TabsContent value="potential" className="mt-4">
          <Suspense fallback={<PendingItems />}>
            <PotentialUsersContent />
          </Suspense>
        </TabsContent>
        <TabsContent value="intended" className="mt-4">
          <Suspense fallback={<PendingItems />}>
            <IntendedUsersContent />
          </Suspense>
        </TabsContent>
        <TabsContent value="customer" className="mt-4">
          <Suspense fallback={<PendingItems />}>
            <CustomersTableContent />
          </Suspense>
        </TabsContent>
      </Tabs>
    </div>
  )
}

export default Customers
