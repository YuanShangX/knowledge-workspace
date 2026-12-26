export interface LocalFile {
  file: File
  path: string
}
export const selectedFiles = (files: FileList | null): LocalFile[] =>
  Array.from(files ?? [], (file) => ({ file, path: file.webkitRelativePath || file.name }))
async function walk(entry: FileSystemEntry, prefix = ''): Promise<LocalFile[]> {
  const path = prefix + entry.name
  if (entry.isFile) {
    const file = await new Promise<File>((resolve, reject) =>
      (entry as FileSystemFileEntry).file(resolve, reject),
    )
    return [{ file, path }]
  }
  const reader = (entry as FileSystemDirectoryEntry).createReader()
  const found: LocalFile[] = []
  while (true) {
    const batch = await new Promise<FileSystemEntry[]>((resolve, reject) =>
      reader.readEntries(resolve, reject),
    )
    if (!batch.length) break
    for (const child of batch) found.push(...(await walk(child, path + '/')))
  }
  return found
}
export async function droppedFiles(transfer: DataTransfer) {
  const entries = Array.from(transfer.items, (item) => item.webkitGetAsEntry?.()).filter(
    (e): e is FileSystemEntry => !!e,
  )
  if (!entries.length) return selectedFiles(transfer.files)
  return (await Promise.all(entries.map((entry) => walk(entry)))).flat()
}
