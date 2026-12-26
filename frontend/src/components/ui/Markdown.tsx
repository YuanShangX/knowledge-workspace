import 'katex/dist/katex.min.css'
import '@/styles/markdown.css'
import { markdownContent } from './markdownContent'

export default function Markdown({ text }: { text: string }) {
  return markdownContent(text)
}
