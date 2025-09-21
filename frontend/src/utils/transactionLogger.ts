import { post } from '@/utils/http'
import { useUserStore } from '@/stores/user'

// 操作类型枚举
export enum ActionType {
  CREATE = 'create',
  UPDATE = 'update', 
  DELETE = 'delete',
  EXPORT = 'export',
  IMPORT = 'import',
  LOGIN = 'login',
  LOGOUT = 'logout',
  UPLOAD = 'upload',
  DOWNLOAD = 'download',
  REGISTER = 'register'
}

// 实体类型枚举
export enum EntityType {
  PROJECT = 'project',
  PLAN = 'plan',
  SHOT = 'shot',
  TEMPLATE = 'template',
  SCRIPT = 'script',
  USER = 'user',
  FILE = 'file',
  SESSION = 'session',
  DATA = 'data'
}

// 操作记录接口
export interface TransactionLogData {
  action: ActionType
  entity_type: EntityType
  entity_id?: number
  entity_name?: string
  details?: string
  file_size?: string
  file_type?: string
  ip_address?: string
  user_agent?: string
}

// 记录用户操作的函数
export const logUserAction = async (logData: TransactionLogData): Promise<void> => {
  try {
    const userStore = useUserStore()
    const user = userStore.user
    
    if (!user) {
      console.warn('Cannot log transaction: User not logged in')
      return
    }

    const payload = {
      user_id: user.id || user.user_id,
      ...logData
    }

    // 添加浏览器信息
    if (typeof window !== 'undefined') {
      payload.ip_address = '127.0.0.1' // 本地开发环境
      payload.user_agent = navigator.userAgent
    }

    await post('/slens/transaction_journal/log', payload)
    console.log('Transaction logged:', logData)
  } catch (error) {
    console.error('Failed to log transaction:', error)
    // 不抛出错误，避免影响主要功能
  }
}

// 便捷的记录函数
export const logProjectCreate = (projectName: string, projectId?: number) => {
  return logUserAction({
    action: ActionType.CREATE,
    entity_type: EntityType.PROJECT,
    entity_id: projectId,
    entity_name: projectName,
    details: `Created new project: ${projectName}`
  })
}

export const logProjectUpdate = (projectName: string, projectId?: number) => {
  return logUserAction({
    action: ActionType.UPDATE,
    entity_type: EntityType.PROJECT,
    entity_id: projectId,
    entity_name: projectName,
    details: `Updated project: ${projectName}`
  })
}

export const logProjectDelete = (projectName: string, projectId?: number) => {
  return logUserAction({
    action: ActionType.DELETE,
    entity_type: EntityType.PROJECT,
    entity_id: projectId,
    entity_name: projectName,
    details: `Deleted project: ${projectName}`
  })
}

export const logPlanCreate = (planName: string, planId?: number) => {
  return logUserAction({
    action: ActionType.CREATE,
    entity_type: EntityType.PLAN,
    entity_id: planId,
    entity_name: planName,
    details: `Created new shooting plan: ${planName}`
  })
}

export const logPlanUpdate = (planName: string, planId?: number) => {
  return logUserAction({
    action: ActionType.UPDATE,
    entity_type: EntityType.PLAN,
    entity_id: planId,
    entity_name: planName,
    details: `Updated shooting plan: ${planName}`
  })
}

export const logPlanDelete = (planName: string, planId?: number) => {
  return logUserAction({
    action: ActionType.DELETE,
    entity_type: EntityType.PLAN,
    entity_id: planId,
    entity_name: planName,
    details: `Deleted shooting plan: ${planName}`
  })
}

export const logShotCreate = (shotName: string, shotId?: number) => {
  return logUserAction({
    action: ActionType.CREATE,
    entity_type: EntityType.SHOT,
    entity_id: shotId,
    entity_name: shotName,
    details: `Created new shot: ${shotName}`
  })
}

export const logShotUpdate = (shotName: string, shotId?: number) => {
  return logUserAction({
    action: ActionType.UPDATE,
    entity_type: EntityType.SHOT,
    entity_id: shotId,
    entity_name: shotName,
    details: `Updated shot: ${shotName}`
  })
}

export const logShotDelete = (shotName: string, shotId?: number) => {
  return logUserAction({
    action: ActionType.DELETE,
    entity_type: EntityType.SHOT,
    entity_id: shotId,
    entity_name: shotName,
    details: `Deleted shot: ${shotName}`
  })
}

export const logTemplateCreate = (templateName: string, templateId?: number) => {
  return logUserAction({
    action: ActionType.CREATE,
    entity_type: EntityType.TEMPLATE,
    entity_id: templateId,
    entity_name: templateName,
    details: `Created new template: ${templateName}`
  })
}

export const logTemplateUpdate = (templateName: string, templateId?: number) => {
  return logUserAction({
    action: ActionType.UPDATE,
    entity_type: EntityType.TEMPLATE,
    entity_id: templateId,
    entity_name: templateName,
    details: `Updated template: ${templateName}`
  })
}

export const logTemplateDelete = (templateName: string, templateId?: number) => {
  return logUserAction({
    action: ActionType.DELETE,
    entity_type: EntityType.TEMPLATE,
    entity_id: templateId,
    entity_name: templateName,
    details: `Deleted template: ${templateName}`
  })
}

export const logFileUpload = (fileName: string, fileSize?: string, fileType?: string) => {
  return logUserAction({
    action: ActionType.UPLOAD,
    entity_type: EntityType.FILE,
    entity_name: fileName,
    details: `Uploaded file: ${fileName}`,
    file_size: fileSize,
    file_type: fileType
  })
}

export const logFileDownload = (fileName: string, fileSize?: string, fileType?: string) => {
  return logUserAction({
    action: ActionType.DOWNLOAD,
    entity_type: EntityType.FILE,
    entity_name: fileName,
    details: `Downloaded file: ${fileName}`,
    file_size: fileSize,
    file_type: fileType
  })
}

export const logExport = (exportType: string, fileName?: string) => {
  return logUserAction({
    action: ActionType.EXPORT,
    entity_type: EntityType.DATA,
    entity_name: fileName || exportType,
    details: `Exported data as ${exportType}`
  })
}

export const logImport = (importType: string, fileName?: string) => {
  return logUserAction({
    action: ActionType.IMPORT,
    entity_type: EntityType.DATA,
    entity_name: fileName || importType,
    details: `Imported data from ${importType}`
  })
}

export const logLogin = () => {
  return logUserAction({
    action: ActionType.LOGIN,
    entity_type: EntityType.SESSION,
    entity_name: 'SLens',
    details: 'User logged in successfully'
  })
}

export const logLogout = () => {
  return logUserAction({
    action: ActionType.LOGOUT,
    entity_type: EntityType.SESSION,
    entity_name: 'SLens',
    details: 'User logged out'
  })
}
