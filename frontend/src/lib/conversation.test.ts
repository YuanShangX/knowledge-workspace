import { afterEach, expect, it, vi } from 'vitest'
import { queries } from '@/api/client'
import { sendQuestion, useConversation } from '@/stores/conversation'
import { useWorkspace } from '@/stores/workspace'
import { useChat } from '@/stores/chat'

function captureTurn(payload: string) {
  vi.stubGlobal('location', { pathname: '/workspace' })
  const fetch = vi.fn(async (_url: string, _init: RequestInit) => new Response(payload))
  vi.stubGlobal('fetch', fetch)
  useWorkspace.getState().toggleChat(true)
  useChat.setState({ id: 2 })
  useConversation.getState().input('创建待办')
  return fetch
}
afterEach(() => {
  useConversation.getState().reset()
  useChat.getState().reset()
  useWorkspace.getState().reset()
  queries.clear()
  vi.unstubAllGlobals()
})

it('回答中断保留已完成的工具入口和原问题，不重放请求或保存残缺答案', async () => {
  const action = { name: 'create_task', status: 'done', link: { kind: 'task', id: 31 } }
  const fetch = captureTurn(
    'event: tools\ndata: ' +
      JSON.stringify([action, { name: 'search_knowledge', status: 'error' }]) +
      '\n\nevent: delta\ndata: "部分回答"\n\nevent: error\ndata: "模型回答中断"\n\n',
  )
  useChat.getState().setMode('general')
  await sendQuestion()
  expect(fetch).toHaveBeenCalledTimes(1)
  expect(JSON.parse(String(fetch.mock.calls[0][1].body))).not.toHaveProperty('all_library')
  const state = useConversation.getState()
  expect(state.text).toBe('创建待办')
  expect(state.error).toEqual(Error('模型回答中断'))
  expect(state.reply).toBeNull()
  expect(state.completed).toEqual([action])
  state.reset()
  expect(useConversation.getState().completed).toEqual([])
})

it('新版本显式声明全库范围，旧服务不发送未识别参数', async () => {
  const fetch = captureTurn('event: done\ndata: {"id":2}\n\n')
  queries.setQueryData(['chats'], [{ id: 2 }])
  await sendQuestion()
  expect(JSON.parse(String(fetch.mock.calls[0][1].body))).not.toHaveProperty('all_library')
  queries.setQueryData(['chats'], [{ id: 2, scope_lost: true }])
  useConversation.getState().input('明确重选全部资料')
  await sendQuestion()
  expect(JSON.parse(String(fetch.mock.calls[1][1].body))).toMatchObject({ all_library: true })
})
