import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Check, LockKeyhole, MessageSquareText, Palette, Target } from 'lucide-react'
import { toast } from 'sonner'
import { api, queries } from '@/api/client'
import type { Account, Profile } from '@/api/auth'
import { Button } from '@/components/ui/button'
import { Modal, PasswordField, Problem } from '@/components/ui/common'
import { ThemeOptions } from '@/components/ui/ThemePicker'

const goals = [
  '日常专业课',
  '考研',
  '英语四级',
  '英语六级',
  '教资',
  '考公',
  '考编',
  '计算机等级',
  '软考',
]
const styles = [
  ['通俗举例', '结合熟悉的例子解释概念'],
  ['严谨推导', '分步骤讲清原理与依据'],
  ['简明扼要', '优先给出结论和重点'],
]
export function Settings({ user }: { user: Account }) {
  const [change, setChange] = useState(false)
  const [profile, set] = useState(user.profile)
  const [subjects, edit] = useState(profile.target_subjects.join('，'))
  const save = useMutation({
    mutationFn: async () => {
      const data: Profile = {
        ...profile,
        target_subjects: subjects
          .split(/[,，、;；]/)
          .map((s) => s.trim())
          .filter(Boolean),
      }
      return (await api.put<Account>('/auth/profile', data)).data
    },
    onSuccess: (updated) => {
      queries.setQueryData(['me'], updated)
      set(updated.profile)
      edit(updated.profile.target_subjects.join('，'))
      toast.success('学习偏好已保存')
    },
  })
  return (
    <div className="page scroll">
      <div className="page-inner narrow">
        <div className="page-head">
          <div>
            <h1>个人设置</h1>
            <p>让伴学讲解和学习计划更贴合你的节奏。</p>
          </div>
        </div>
        <div className="panel row between wrap">
          <div className="row">
            <div className="avatar large">{user.username[0]}</div>
            <div>
              <h3>{user.username}</h3>
              <small>{user.email || '个人账号'}</small>
            </div>
          </div>
          <Button variant="outline" onClick={() => setChange(true)}>
            <LockKeyhole />
            修改密码
          </Button>
        </div>
        <section className="panel stack">
          <div className="row between wrap">
            <h2 className="row">
              <Palette size={20} />
              外观主题
            </h2>
            <small>切换后自动保存在此浏览器</small>
          </div>
          <ThemeOptions />
        </section>
        <form
          className="stack"
          onSubmit={(e) => {
            e.preventDefault()
            save.mutate()
          }}
        >
          <section className="panel stack">
            <h2 className="row">
              <Target size={20} />
              学习目标
            </h2>
            <div className="row wrap choices">
              {goals.map((g) => (
                <button
                  key={g}
                  className="chip"
                  type="button"
                  aria-pressed={profile.target_exam_type === g}
                  onClick={() =>
                    set({ ...profile, target_exam_type: profile.target_exam_type === g ? null : g })
                  }
                >
                  {g}
                </button>
              ))}
            </div>
            <div className="form-grid">
              <label className="field">
                当前目标
                <input
                  placeholder="选择上方目标或自行填写"
                  value={profile.target_exam_type || ''}
                  maxLength={64}
                  onChange={(e) => set({ ...profile, target_exam_type: e.target.value || null })}
                />
              </label>
              <label className="field">
                目标日期
                <input
                  type="date"
                  value={profile.target_exam_date || ''}
                  onChange={(e) => set({ ...profile, target_exam_date: e.target.value || null })}
                />
              </label>
              <label className="field">
                学习科目
                <input
                  placeholder="多个科目用逗号分隔"
                  value={subjects}
                  onChange={(e) => edit(e.target.value)}
                />
              </label>
              <label className="field">
                每日学习时长（分钟）
                <input
                  type="number"
                  min="0"
                  max="1440"
                  placeholder="填写可支配时间"
                  value={profile.daily_study_minutes ?? ''}
                  onChange={(e) =>
                    set({
                      ...profile,
                      daily_study_minutes: e.target.value === '' ? null : Number(e.target.value),
                    })
                  }
                />
              </label>
            </div>
          </section>
          <section className="panel stack">
            <h2 className="row">
              <MessageSquareText size={20} />
              AI 讲解偏好
            </h2>
            <div className="form-grid thirds">
              {styles.map(([name, hint]) => (
                <button
                  type="button"
                  key={name}
                  className="style-choice"
                  aria-pressed={profile.preferred_style === name}
                  onClick={() => set({ ...profile, preferred_style: name })}
                >
                  <strong>{name}</strong>
                  <small>{hint}</small>
                </button>
              ))}
            </div>
            <label className="field">
              讲解方式
              <input
                maxLength={128}
                placeholder="或自定义偏好，例如先用图示再推导"
                value={profile.preferred_style || ''}
                onChange={(e) => set({ ...profile, preferred_style: e.target.value || null })}
              />
            </label>
            <label className="field">
              回答详略
              <select
                value={profile.answer_detail ?? ''}
                onChange={(e) =>
                  set({
                    ...profile,
                    answer_detail: (e.target.value || null) as Profile['answer_detail'],
                  })
                }
              >
                <option value="">按问题调整</option>
                {['简短', '适中', '详细'].map((label) => (
                  <option key={label}>{label}</option>
                ))}
              </select>
            </label>
            <label className="field">
              伴学记忆
              <textarea
                rows={4}
                placeholder="例如高数先讲几何直觉，再给出公式推导"
                maxLength={1800}
                value={profile.agent_memory_notes || ''}
                onChange={(e) => set({ ...profile, agent_memory_notes: e.target.value || null })}
              />
              <small>
                与当前账号的讲解偏好一起用于后续伴学对话。不会传给作业批改。清空内容并保存即可移除。
              </small>
            </label>
          </section>
          {save.isError && <Problem error={save.error} />}
          <div className="actions">
            <Button busy={save.isPending} type="submit">
              <Check />
              保存设置
            </Button>
          </div>
        </form>
        {change && <PasswordDialog onClose={() => setChange(false)} />}
      </div>
    </div>
  )
}
function PasswordDialog({ onClose }: { onClose: () => void }) {
  const change = useMutation({
    mutationFn: async (form: FormData) => api.put('/auth/password', Object.fromEntries(form)),
    onSuccess: () => {
      onClose()
      toast.success('密码已修改，其他设备需要重新登录')
    },
  })
  return (
    <Modal open title="修改密码" onClose={onClose}>
      <form
        className="stack"
        onSubmit={(e) => {
          e.preventDefault()
          change.mutate(new FormData(e.currentTarget))
        }}
      >
        <PasswordField label="当前密码" name="current_password" autoComplete="current-password" />
        <PasswordField
          label="新密码"
          name="new_password"
          autoComplete="new-password"
          placeholder="至少 8 个字符"
        />
        {change.isError && <Problem error={change.error} />}
        <div className="actions">
          <Button variant="outline" onClick={onClose}>
            取消
          </Button>
          <Button busy={change.isPending} type="submit">
            更新密码
          </Button>
        </div>
      </form>
    </Modal>
  )
}
