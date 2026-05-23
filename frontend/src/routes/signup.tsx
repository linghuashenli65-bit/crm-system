import { zodResolver } from "@hookform/resolvers/zod"
import {
  createFileRoute,
  Link as RouterLink,
  redirect,
} from "@tanstack/react-router"
import { useState, useEffect } from "react"
import { useForm } from "react-hook-form"
import { z } from "zod"

import { AuthLayout } from "@/components/Common/AuthLayout"
import { Button } from "@/components/ui/button"
import {
  Form,
  FormControl,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form"
import { Input } from "@/components/ui/input"
import { LoadingButton } from "@/components/ui/loading-button"
import { PasswordInput } from "@/components/ui/password-input"
import useAuth, { isLoggedIn } from "@/hooks/useAuth"
import { UsersService } from "@/client"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"
import { OpenAPI } from "@/client/core/OpenAPI"

const formSchema = z
  .object({
    email: z.string().min(1, { message: "请输入邮箱" }).email({ message: "请输入有效的邮箱地址" }),
    full_name: z.string().min(1, { message: "请输入姓名" }),
    password: z
      .string()
      .min(1, { message: "请输入密码" })
      .min(8, { message: "密码至少8个字符" }),
    confirm_password: z
      .string()
      .min(1, { message: "请确认密码" }),
    email_code: z.string().min(1, { message: "请输入验证码" }),
    captcha_code: z.string().min(1, { message: "请输入图片验证码" }),
  })
  .refine((data) => data.password === data.confirm_password, {
    message: "两次输入的密码不一致",
    path: ["confirm_password"],
  })

type FormData = z.infer<typeof formSchema>

export const Route = createFileRoute("/signup")({
  component: SignUp,
  beforeLoad: async () => {
    if (isLoggedIn()) {
      throw redirect({
        to: "/",
      })
    }
  },
  head: () => ({
    meta: [
      {
        title: "注册 - FastAPI Cloud",
      },
    ],
  }),
})

// 验证码相关接口
interface CaptchaData {
  key: string
  image: string
}

async function fetchCaptcha(): Promise<CaptchaData> {
  const response = await fetch(`${OpenAPI.BASE}/api/v1/captcha/generate`, {
    method: "POST",
  })
  if (!response.ok) {
    throw new Error("获取验证码失败")
  }
  const result = await response.json()
  // 统一响应格式：{ status, messages, datas }
  if (result.datas) {
    return result.datas
  }
  return result
}

// 发送邮箱验证码 API
async function sendVerificationCode(email: string, purpose: string, captchaKey: string, captchaCode: string) {
  const response = await fetch(`${OpenAPI.BASE}/api/v1/login/send-code`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ email, purpose, captcha_key: captchaKey, captcha_code: captchaCode }),
  })
  if (!response.ok) {
    const error = await response.json()
    throw new Error(error.detail || "发送验证码失败")
  }
  return response.json()
}

function SignUp() {
  const { signUpMutation } = useAuth()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const [countdown, setCountdown] = useState(0)
  const [isSendingCode, setIsSendingCode] = useState(false)
  const [captcha, setCaptcha] = useState<CaptchaData | null>(null)

  const form = useForm<FormData>({
    resolver: zodResolver(formSchema),
    mode: "onBlur",
    criteriaMode: "all",
    defaultValues: {
      email: "",
      full_name: "",
      password: "",
      confirm_password: "",
      email_code: "",
      captcha_code: "",
    },
  })

  const email = form.watch("email")
  const captchaCode = form.watch("captcha_code")

  // 加载验证码
  const loadCaptcha = async () => {
    try {
      const data = await fetchCaptcha()
      setCaptcha(data)
    } catch (error: any) {
      const message = error?.message || "获取验证码失败"
      showErrorToast(message)
    }
  }

  // 组件挂载时加载验证码
  useEffect(() => {
    loadCaptcha()
  }, [])

  const sendCode = async () => {
    if (!email || !form.getFieldState("email").isValid) {
      form.setError("email", { message: "请先输入有效的邮箱地址" })
      return
    }

    if (!captchaCode || captchaCode.length < 4) {
      form.setError("captcha_code", { message: "请先输入图片验证码" })
      return
    }

    if (!captcha) {
      showErrorToast("请先获取图片验证码")
      return
    }

    setIsSendingCode(true)
    try {
      await sendVerificationCode(email, "register", captcha.key, captchaCode)
      showSuccessToast("验证码已发送至您的邮箱")
      // 开始倒计时
      setCountdown(60)
      // 刷新图片验证码
      loadCaptcha()
    } catch (error: any) {
      const message = error?.message || "发送验证码失败"
      showErrorToast(message)
      // 刷新图片验证码
      loadCaptcha()
    } finally {
      setIsSendingCode(false)
    }
  }

  // 倒计时
  useEffect(() => {
    if (countdown > 0) {
      const timer = setTimeout(() => {
        setCountdown(countdown - 1)
      }, 1000)
      return () => clearTimeout(timer)
    }
  }, [countdown])

  const onSubmit = (data: FormData) => {
    if (signUpMutation.isPending) return

    // exclude confirm_password from submission data
    const { confirm_password: _confirm_password, captcha_code: _captcha_code, ...submitData } = data
    signUpMutation.mutate(submitData)
  }

  return (
    <AuthLayout>
      <Form {...form}>
        <form
          onSubmit={form.handleSubmit(onSubmit)}
          className="flex flex-col gap-6"
        >
          <div className="flex flex-col items-center gap-2 text-center">
            <h1 className="text-2xl font-bold">创建账户</h1>
          </div>

          <div className="grid gap-4">
            <FormField
              control={form.control}
              name="full_name"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>姓名</FormLabel>
                  <FormControl>
                    <Input
                      data-testid="full-name-input"
                      placeholder="请输入姓名"
                      type="text"
                      {...field}
                    />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />

            <FormField
              control={form.control}
              name="email"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>邮箱</FormLabel>
                  <FormControl>
                    <Input
                      data-testid="email-input"
                      placeholder="user@example.com"
                      type="email"
                      {...field}
                    />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />

            {/* 图片验证码 */}
            <FormField
              control={form.control}
              name="captcha_code"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>图片验证码</FormLabel>
                  <div className="flex gap-2">
                    <FormControl>
                      <Input
                        data-testid="captcha-input"
                        placeholder="请输入图片验证码"
                        maxLength={4}
                        {...field}
                      />
                    </FormControl>
                    <Button
                      type="button"
                      variant="outline"
                      onClick={loadCaptcha}
                      className="p-0 h-10 w-24"
                    >
                      {captcha ? (
                        <img 
                          src={`data:image/png;base64,${captcha.image}`} 
                          alt="验证码" 
                          className="h-full w-full object-contain cursor-pointer"
                          onClick={loadCaptcha}
                        />
                      ) : (
                        "加载中..."
                      )}
                    </Button>
                  </div>
                  <FormMessage />
                </FormItem>
              )}
            />

            {/* 邮箱验证码 */}
            <FormField
              control={form.control}
              name="email_code"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>邮箱验证码</FormLabel>
                  <div className="flex gap-2">
                    <FormControl>
                      <Input
                        data-testid="code-input"
                        placeholder="请输入验证码"
                        maxLength={6}
                        {...field}
                      />
                    </FormControl>
                    <Button
                      type="button"
                      variant="outline"
                      onClick={sendCode}
                      disabled={countdown > 0 || isSendingCode}
                    >
                      {countdown > 0 ? `${countdown}秒后重发` : isSendingCode ? "发送中..." : "获取验证码"}
                    </Button>
                  </div>
                  <FormMessage />
                </FormItem>
              )}
            />

            <FormField
              control={form.control}
              name="password"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>密码</FormLabel>
                  <FormControl>
                    <PasswordInput
                      data-testid="password-input"
                      placeholder="请输入密码"
                      {...field}
                    />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />

            <FormField
              control={form.control}
              name="confirm_password"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>确认密码</FormLabel>
                  <FormControl>
                    <PasswordInput
                      data-testid="confirm-password-input"
                      placeholder="请再次输入密码"
                      {...field}
                    />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />

            <LoadingButton
              type="submit"
              className="w-full"
              loading={signUpMutation.isPending}
            >
              注册
            </LoadingButton>
          </div>

          <div className="text-center text-sm">
            已有账户？{" "}
            <RouterLink to="/login" className="underline underline-offset-4">
              登录
            </RouterLink>
          </div>
        </form>
      </Form>
    </AuthLayout>
  )
}

export default SignUp
