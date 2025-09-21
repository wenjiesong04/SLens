import { get, post, put, del, patch } from '@/utils/http'

export interface TemplateDTO {
  id: number
  is_system: boolean
  created_by: number | null
  name: string
  description: string
  column_config: Array<{
    key: string
    label: string
    width: number
    visible: boolean
  }>
  default_values: Record<string, any>
  is_deleted: boolean
  created_at: string
  updated_at: string
}

export interface CreateTemplateRequest {
  name: string
  description?: string
  column_config?: Array<{
    key: string
    label: string
    width: number
    visible: boolean
  }>
  default_values?: Record<string, any>
}

export interface UpdateTemplateRequest {
  name?: string
  description?: string
  column_config?: Array<{
    key: string
    label: string
    width: number
    visible: boolean
  }>
  default_values?: Record<string, any>
}

// 获取模板列表
export const getTemplates = (scope: 'all' | 'system' | 'mine' = 'all') =>
  get<{ code: number; data: TemplateDTO[]; message: string }>(`/slens/api/templates?scope=${scope}`)

// 创建新模板
export const createTemplate = (templateData: CreateTemplateRequest) =>
  post<{ code: number; data: TemplateDTO; message: string }>(`/slens/api/templates`, templateData)

// 更新模板
export const updateTemplate = (templateId: number, templateData: UpdateTemplateRequest) =>
  patch<{ code: number; data: TemplateDTO; message: string }>(`/slens/api/templates/${templateId}`, templateData)

// 删除模板
export const deleteTemplate = (templateId: number) =>
  del<{ code: number; message: string }>(`/slens/api/templates/${templateId}`)

// 克隆模板
export const cloneTemplate = (templateId: number) =>
  post<{ code: number; data: { template_id: number }; message: string }>(`/slens/api/templates/${templateId}/clone`)

// 设置默认模板
export const setDefaultTemplate = (templateId: number) =>
  post<{ code: number; data: { user_template_id: number; template_id: number; is_default: boolean }; message: string }>(`/slens/api/templates/${templateId}/set_default`)

// 获取默认模板
export const getDefaultTemplate = () =>
  get<{ code: number; data: TemplateDTO; message: string }>(`/slens/api/templates/default`)

// 应用模板到镜头
export const applyTemplateToLens = (planId: number, templateId: number, orderIndex: number, lensNo?: string) =>
  post<{ code: number; data: { lens_id: number; order_index: number; lens_no: string; name: string }; message: string }>(`/slens/api/shooting_plans/${planId}/lenses/apply_template`, {
    template_id: templateId,
    order_index: orderIndex,
    lens_no: lensNo
  })
