import { postForm } from '@/utils/http'
import { logFileUpload } from '@/utils/transactionLogger'

export type UploadKind = 'upload' | 'gen'

export interface UploadMeta {
  user_id?: number | string
  project_id?: number | string
  plan_id?: number | string
  lens_id?: number | string
  kind?: UploadKind
  update_field?: 'storyboard_image' | 'reference_image'
}

// 上传镜头相关图片，返回后端提供的可访问 URL
export async function uploadLensImage(file: File, meta: UploadMeta) {
  const fd = new FormData()
  fd.append('file', file)
  if (meta.user_id != null) fd.append('user_id', String(meta.user_id))
  if (meta.project_id != null) fd.append('project_id', String(meta.project_id))
  if (meta.plan_id != null) fd.append('plan_id', String(meta.plan_id))
  if (meta.lens_id != null) fd.append('lens_id', String(meta.lens_id))
  if (meta.kind) fd.append('kind', meta.kind)
  if (meta.update_field) fd.append('update_field', meta.update_field)

  const res = await postForm<{ code: number; data?: { url: string; rel_path: string } }>(
    '/slens/media/upload',
    fd
  )

  if ((res as any)?.code === 200) {
    // 记录文件上传操作
    const fileSize = (file.size / 1024).toFixed(2) + 'KB'
    const fileType = file.type || file.name.split('.').pop() || 'unknown'
    await logFileUpload(file.name, fileSize, fileType)
    
    return res.data
  }
  throw new Error('Upload failed')
}

export interface ListMeta {
  user_id?: number | string
  project_id?: number | string
  plan_id?: number | string
  lens_id?: number | string
  kind?: UploadKind
}

export async function listMedia(meta: ListMeta) {
  const qs = new URLSearchParams()
  if (meta.user_id != null) qs.append('user_id', String(meta.user_id))
  if (meta.project_id != null) qs.append('project_id', String(meta.project_id))
  if (meta.plan_id != null) qs.append('plan_id', String(meta.plan_id))
  if (meta.lens_id != null) qs.append('lens_id', String(meta.lens_id))
  if (meta.kind) qs.append('kind', meta.kind)
  const { get } = await import('@/utils/http')
  return get<{ code: number; data: Array<{ url: string; rel_path: string; name: string; size: number }> }>(
    `/slens/media/list?${qs.toString()}`
  )
}
