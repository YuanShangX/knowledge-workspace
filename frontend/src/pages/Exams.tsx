import { useSearchParams } from 'react-router'
import { ExamBoard } from '@/components/exams/ExamBoard'
import { SchoolBoard } from '@/components/exams/SchoolBoard'
import '@/styles/exams.css'

export default function Exams() {
  const [params, set] = useSearchParams(),
    school = params.get('tab') === 'schools'
  return (
    <div className="page scroll">
      <div className="page-inner">
        <div className="page-head">
          <div>
            <h1>考试信息</h1>
            <p>按批次查看考试节点，核对院校招生目录与历年录取情况。</p>
          </div>
          <div className="segments">
            <button aria-pressed={!school} onClick={() => set({})}>
              考试日程
            </button>
            <button aria-pressed={school} onClick={() => set({ tab: 'schools' })}>
              考研院校
            </button>
          </div>
        </div>
        {school ? <SchoolBoard /> : <ExamBoard />}
        <small>
          日期按天展示，报名与缴费截止时刻请查看对应考区公告。公开数据按公告核对后更新，变更以官方原文为准。
        </small>
      </div>
    </div>
  )
}
