import { Link } from 'react-router'
import { useMutation } from '@tanstack/react-query'
import { ArrowRight } from 'lucide-react'
import { api, queries, sessionChanged } from '@/api/client'
import type { Account } from '@/api/auth'
import { Button } from '@/components/ui/button'
import { Brand, PasswordField, Problem } from '@/components/ui/common'
import { ThemeMenu } from '@/components/ui/ThemePicker'
import '@/styles/auth.css'

export function Login({ register = false }: { register?: boolean }) {
  const submit = useMutation({
    mutationFn: async (form: FormData) => {
      const data = Object.fromEntries(form)
      if (!data.email) delete data.email
      return (await api.post<Account>(register ? '/auth/register' : '/auth/login', data)).data
    },
    onSuccess: (user) => {
      queries.setQueryData(['me'], user)
      sessionChanged()
    },
  })
  return (
    <main className="auth-view">
      <ThemeMenu login />
      <section className="art-panel">
        <Brand />
        <div className="hero-text">
          <h1>
            静下来，
            <br />
            读懂每一页。
          </h1>
          <p>从一段摘录，到自己的知识体系。</p>
        </div>
        <img className="scenery" src="/lake.svg" alt="" />
      </section>
      <section className="auth-form">
        <form
          className="stack"
          onSubmit={(e) => {
            e.preventDefault()
            submit.mutate(new FormData(e.currentTarget))
          }}
        >
          <Brand />
          <div className="auth-heading">
            <h2>{register ? '创建你的账号' : '欢迎回来'}</h2>
            <p>{register ? '为你的资料、笔记与学习记录留一个空间。' : '登录知屿，继续你的学习。'}</p>
          </div>
          <label className="field">
            用户名
            <input
              name="username"
              required
              minLength={2}
              maxLength={64}
              autoComplete="username"
              placeholder={register ? '中文、字母、数字或 - _' : '请输入用户名'}
              autoFocus
            />
          </label>
          {register && (
            <label className="field">
              邮箱（选填）
              <input
                name="email"
                autoComplete="email"
                type="email"
                maxLength={254}
                placeholder="你的常用邮箱"
              />
            </label>
          )}
          <PasswordField
            label="密码"
            name="password"
            autoComplete={register ? 'new-password' : 'current-password'}
            placeholder={register ? '至少 8 个字符' : '请输入密码'}
          />
          {submit.isError && <Problem error={submit.error} />}
          <Button busy={submit.isPending} size="lg" type="submit">
            {register ? '注册并设置目标' : '登录'}
            <ArrowRight />
          </Button>
          <p className="switch-login">
            {register ? '已有账号？' : '第一次使用知屿？'}
            <Link to={register ? '/login' : '/register'}>{register ? '返回登录' : '创建账号'}</Link>
          </p>
        </form>
      </section>
    </main>
  )
}
