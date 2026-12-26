import { isReady } from '@/api/library'
import { noSources, type useSourceSelection } from '@/api/sources'
import { Button } from '@/components/ui/button'
import { Loading, Problem } from '@/components/ui/common'

export const toggleId = (items: number[], id: number) =>
  items.includes(id) ? items.filter((k) => k !== id) : [...items, id]

export function SourcesPicker({
  value,
  change,
  library,
  check,
  selected,
}: ReturnType<typeof useSourceSelection>) {
  const { data, error, refetch } = library
  if (error) return <Problem error={error} retry={refetch} />
  if (!data || !check) return <Loading />
  const path = (id: number) =>
    check.paths
      .get(id)
      ?.map((f) => f.name)
      .join(' / ')
  return (
    <>
      <div className="picker">
        <label>
          <input
            type="checkbox"
            checked={value.all_library}
            onChange={() => change({ ...noSources, all_library: !value.all_library })}
          />
          全部已就绪资料
        </label>
        {!value.all_library && (
          <>
            {data.folders.map((f) => (
              <label key={'f' + f.id}>
                <input
                  type="checkbox"
                  checked={value.folder_ids.includes(f.id)}
                  onChange={() => change({ ...value, folder_ids: toggleId(value.folder_ids, f.id) })}
                />
                <span>{path(f.id)}</span>
                <small>含子目录</small>
              </label>
            ))}
            {data.documents.map((d) => {
              const ready = isReady(d)
              const included = check.included.has(d.id)
              const explicit = value.document_ids.includes(d.id)
              return (
                <label key={'d' + d.id}>
                  <input
                    type="checkbox"
                    disabled={(!ready && !explicit) || included}
                    checked={included || explicit}
                    onChange={() =>
                      change({ ...value, document_ids: toggleId(value.document_ids, d.id) })
                    }
                  />
                  <span>
                    {d.file_name}
                    {d.folder_id && <small>{path(d.folder_id)}</small>}
                  </span>
                  <small>{ready ? (d.note_id ? '笔记' : d.file_type.toUpperCase()) : '未就绪'}</small>
                </label>
              )
            })}
          </>
        )}
        {!selected && !data.documents.length && <small>还没有可用的资料，请先上传或创建笔记。</small>}
      </div>
      {check.unavailable > 0 ? (
        <div role="alert" className="row between wrap">
          <small>有 {check.unavailable} 项已选资料被删除或尚未就绪，请稍候或重新选择。</small>
          <Button variant="outline" size="sm" onClick={() => change(check.retained)}>
            移除失效选项
          </Button>
        </div>
      ) : selected && check.empty ? (
        <small role="status">所选范围暂无已就绪的资料，请先上传或检查索引状态。</small>
      ) : null}
    </>
  )
}
