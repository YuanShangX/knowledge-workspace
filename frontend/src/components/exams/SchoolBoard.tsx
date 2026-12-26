import { useState } from 'react'
import { GraduationCap, Search } from 'lucide-react'
import { usePrograms, type Program, type SearchParams } from '@/api/exams'
import { Empty, Loading, Problem } from '@/components/ui/common'
import { Button } from '@/components/ui/button'
import { Sources } from './Sources'

const noInfo = '暂无官方公开数据'
function ProgramCard({ row }: { row: Program }) {
  return (
    <article className="stack panel program-card">
      <header className="row between wrap">
        <div>
          <small>
            {[row.school_name, row.college_name, row.study_type].filter(Boolean).join(' · ')}
          </small>
          <h2>
            {row.major_name} <span>{row.major_code || noInfo}</span>
          </h2>
        </div>
        <strong className="tag-ok">{row.year} 年</strong>
      </header>
      <dl className="admission-stats">
        {[
          ['招生人数', row.enroll_count],
          ['录取最低分', row.min_admit_score],
          ['录取平均分', row.avg_admit_score],
        ].map(([label, n]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{n == null ? <small>{noInfo}</small> : Number(n)}</dd>
          </div>
        ))}
      </dl>
      <dl className="program-data">
        {[
          ['初试科目', row.exam_subjects],
          ['复试线', row.retest_score_line],
          ['报录比', row.ratio_note],
          ['统计口径', row.count_note],
        ].map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{value || noInfo}</dd>
          </div>
        ))}
      </dl>
      <Sources
        date={row.checked_on}
        links={[{ label: '官方来源', url: row.source_url }, ...row.official_links]}
      />
    </article>
  )
}
const initial: SearchParams = { school: '', major: '', size: 6, page: 1 }
export function SchoolBoard() {
  const [params, apply] = useState(initial),
    [input, change] = useState(initial),
    result = usePrograms(params)
  const years = new Set([...(result.data?.years ?? []), ...(input.year ? [input.year] : [])])
  function navigate(page: number) {
    apply({ ...params, page })
    document.querySelector('.program-search')?.scrollIntoView({ block: 'start' })
  }
  return (
    <>
      <form
        className="program-search row wrap"
        onSubmit={(e) => {
          e.preventDefault()
          apply({ ...input, school: input.school.trim(), major: input.major.trim(), page: 1 })
        }}
      >
        <input
          aria-label="院校或学院"
          placeholder="院校或学院"
          maxLength={128}
          value={input.school}
          onChange={(e) => change({ ...input, school: e.target.value })}
        />
        <input
          aria-label="专业名称或代码"
          placeholder="专业名称或代码"
          maxLength={128}
          value={input.major}
          onChange={(e) => change({ ...input, major: e.target.value })}
        />
        <select
          aria-label="招生年度"
          value={input.year || ''}
          onChange={(e) => change({ ...input, year: Number(e.target.value) || undefined })}
        >
          <option value="">全部年度</option>
          {Array.from(years, (y) => (
            <option key={y} value={y}>
              {y} 年
            </option>
          ))}
        </select>
        <Button type="submit">
          <Search />
          查询
        </Button>
        <Button
          type="button"
          variant="outline"
          onClick={() => {
            change(initial)
            apply(initial)
          }}
        >
          重置
        </Button>
      </form>
      {result.isPending ? (
        <Loading />
      ) : result.error ? (
        <Problem error={result.error} retry={result.refetch} />
      ) : result.data.total === 0 ? (
        <Empty
          icon={GraduationCap}
          title="未收录匹配的院校专业"
          hint="试试学校全名、专业代码或其他招生年份。未收录不代表院校不招生。"
        />
      ) : (
        <>
          <div className="row between wrap">
            <small>已收录 {result.data.total} 条匹配记录，按同专业年份降序展示。</small>
          </div>
          <div className="program-grid">
            {result.data.items.map((row) => (
              <ProgramCard key={row.id} row={row} />
            ))}
          </div>
          {result.data.total > params.size && (
            <nav className="row actions" aria-label="院校翻页">
              <Button
                size="sm"
                variant="outline"
                disabled={params.page === 1}
                onClick={() => navigate(params.page - 1)}
              >
                上一页
              </Button>
              <small>
                {params.page} / {Math.ceil(result.data.total / params.size)}
              </small>
              <Button
                size="sm"
                variant="outline"
                disabled={params.page * params.size >= result.data.total}
                onClick={() => navigate(params.page + 1)}
              >
                下一页
              </Button>
            </nav>
          )}
        </>
      )}
    </>
  )
}
