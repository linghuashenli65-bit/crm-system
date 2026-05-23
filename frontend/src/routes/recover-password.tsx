import { zodResolver } from "@hookform/resolvers/zod"
import {
  createFileRoute,
  Link as RouterLink,
  redirect,
  useNavigate,
} from "@tanstack/react-router"
import { useForm } from "react-hook-form"
import { z } from "zod"
import { useState, useEffect } from "react"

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
import { isLoggedIn } from "@/hooks/useAuth"
import useCustomToast from "@/hooks/useCustomToast"
import { OpenAPI } from "@/client/core/OpenAPI"

const formSchema = z.object({
  email: z.string().min(1, { message: "请输入邮箱" }).email({ message: "请输入有效的邮箱地址" }),
  captcha_code: z.string().min(1, { message: "请输入图片验证码" }),
  email_code: z.string().min(1, { message: "请输入邮箱验证码" }),
})

type FormData = z.infer<typeof formSchema>

export const Route = createFileRoute("/recover-password")({
  component: RecoverPassword,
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
        title: "找回密码 - FastAPI Cloud",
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
  if (result.datas) {
    return result.datas
  }
  return result
}

// 发送邮箱验证码
async function sendEmailCode(email: string, captchaKey: string, captchaCode: string) {
  const response = await fetch(`${OpenAPI.BASE}/api/v1/login/send-code`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ email, purpose: "reset_password", captcha_key: captchaKey, captcha_code: captchaCode }),
  })
  if (!response.ok) {
    const error = await response.json()
    throw new Error(error.detail || "发送验证码失败")
  }
  return response.json()
}

// 验证邮箱验证码并获取重置token
async function verifyAndGetToken(email: string, emailCode: string) {
  const response = await fetch(`${OpenAPI.BASE}/api/v1/login/verify-reset-code`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ email, email_code: emailCode }),
  })
  if (!response.ok) {
    const error = await response.json()
    throw new Error(error.detail || "验证失败")
  }
  const result = await response.json()
  return result.datas?.token
}

function RecoverPassword() {
  const navigate = useNavigate()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const [countdown, setCountdown] = useState(0)
  const [isSendingCode, setIsSendingCode] = useState(false)
  const [captcha, setCaptcha] = useState<CaptchaData | null>(null)
  const [step, setStep] = useState<"verify" | "reset">("verify")
  const [resetToken, setResetToken] = useState("")

  const form = useForm<FormData>({
    resolver: zodResolver(formSchema),
    mode: "onBlur",
    defaultValues: {
      email: "",
      captcha_code: "",
      email_code: "",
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
      showErrorToast(error?.message || "获取验证码失败")
    }
  }

  useEffect(() => {
    loadCaptcha()
  }, [])

  // 倒计时
  useEffect(() => {
    if (countdown > 0) {
      const timer = setTimeout(() => setCountdown(countdown - 1), 1000)
      return () => clearTimeout(timer)
    }
  }, [countdown])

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
      await sendEmailCode(email, captcha.key, captchaCode)
      showSuccessToast("验证码已发送至您的邮箱")
      setCountdown(60)
      loadCaptcha()
    } catch (error: any) {
      showErrorToast(error?.message || "发送验证码失败")
      loadCaptcha()
    } finally {
      setIsSendingCode(false)
    }
  }

  const onSubmit = async (data: FormData) => {
    try {
      const token = await verifyAndGetToken(data.email, data.email_code)
      setResetToken(token)
      setStep("reset")
    } catch (error: any) {
      showErrorToast(error?.message || "验证失败")
    }
  }

  if (step === "reset") {
    navigate({ to: "/reset-password", search: { token: resetToken, email: email } })
    return null
  }

  return (
    <AuthLayout>
      <Form {...form}>
        <form
          onSubmit={form.handleSubmit(onSubmit)}
          className="flex flex-col gap-6"
        >
          <div className="flex flex-col items-center gap-2 text-center">
            <h1 className="text-2xl font-bold">找回密码</h1>
            <p className="text-sm text-muted-foreground">验证邮箱后重置密码</p>
          </div>

          <div className="grid gap-4">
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

            <LoadingButton type="submit" className="w-full">
              验证
            </LoadingButton>
          </div>

          <div className="text-center text-sm">
            想起密码了？{" "}
            <RouterLink to="/login" className="underline underline-offset-4">
              登录
            </RouterLink>
          </div>
        </form>
      </Form>
    </AuthLayout>
  )
}
