import { useState } from 'react'
import { Link } from 'react-router'
import { useMutation } from '@tanstack/react-query'
import { ArrowUpRight, MessageSquareText, Sparkles } from 'lucide-react'
import { toast } from 'sonner'
import { useMe } from '@/api/auth'
import { api } from '@/api/client'
import { useInsights, refreshInsights } from '@/api/learning'
import { Report } from '@/components/learning/Report'
import { Distribution, Metrics } from '@/components/learning/Statistics'
import { Button } from '@/components/ui/button'
import { Loading, Problem } from '@/components/ui/common'
import '@/styles/insights.css'

export default function Insights() {
  const [days, choose] = useState(7)
  const profile = useMe().data?.profile,
    query = useInsights(days),
    data = query.data?.evidence
  const generate = useMutation({
    mutationFn: () => api.post('/learning/evaluate', { days }, { timeout: 300000 }),
    onSuccess: async () => {
      await refreshInsights()
      toast.success('已更新阶段评价')
    },
  })
  const canAssess =
    data &&
    !!(
      data.practice_attempts ||
      data.assessed_points ||
      data.wrong_questions ||
      data.tasks.total ||
      data.focus_seconds
    )
  const report = query.data?.stage_report
  return (
    <div className="page scroll">
      <div className="page-inner insights">
        <div className="page-head">
          <div>
            <h1>学习画像</h1>
            <p>结合当前掌握度和近期记录，看看下一步可以练什么。</p>
          </div>
          <div className="segments">
            {[7, 30, 90].map((n) => (
              <button
                key={n}
                disabled={generate.isPending}
                aria-pressed={days === n}
                onClick={() => {
                  choose(n)
                  generate.reset()
                }}
              >
                近 {n} 天
              </button>
            ))}
          </div>
        </div>
        {query.isPending ? (
          <Loading />
        ) : query.error ? (
          <Problem error={query.error} retry={query.refetch} />
        ) : (
          data && (
            <>
              <Metrics data={data} />
              <div className="insights-caption row between wrap">
                <small>
                  {data.start} 至 {data.end} · 掌握度为当前状态，专注只统计已结束的会话。
                </small>
                <Link to="/planning">
                  计划与专注 <ArrowUpRight size={14} />
                </Link>
              </div>
              <Distribution data={data} />
              <div className="panel row between wrap assess-box">
                <div className="flex-fill">
                  <h2>阶段评价</h2>
                  <p>
                    {canAssess
                      ? '根据当前数据生成建议，仅保留最近一份报告及生成依据。'
                      : '完成练习、添加待办或结束一次专注后即可生成。'}
                  </p>
                </div>
                <Button
                  disabled={!canAssess}
                  busy={generate.isPending}
                  onClick={() => generate.mutate()}
                >
                  <Sparkles />
                  {generate.isPending ? '正在分析' : report ? '重新评价' : '生成阶段评价'}
                </Button>
              </div>
              {generate.error && <Problem error={generate.error} retry={query.refetch} />}
              {report && <Report report={report} />}
              <div className="panel stack companion-memory">
                <div className="row between wrap">
                  <h2 className="row">
                    <MessageSquareText size={18} />
                    伴学记忆
                  </h2>
                  <Link to="/settings">
                    管理偏好 <ArrowUpRight size={14} />
                  </Link>
                </div>
                <div className="row wrap">
                  <span className="tag-ok">{profile?.preferred_style || '默认讲解'}</span>
                  <span className="tag-ok">{profile?.answer_detail || '按问题调整详略'}</span>
                </div>
                <p>
                  {profile?.agent_memory_notes ||
                    '尚未保存额外偏好。在聊天中选择「记住学习偏好」，或从个人设置中填写。'}
                </p>
                <small>伴学助手会参考你的偏好、当前知识状态和近期错因。作业批改使用独立上下文。</small>
              </div>
            </>
          )
        )}
      </div>
    </div>
  )
}
