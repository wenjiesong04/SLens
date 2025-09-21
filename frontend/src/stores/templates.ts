import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

// 模版数据结构
export interface TemplateItem {
  id: number
  order_index: number
  lens_no: string
  storyboard_image?: string
  reference_image?: string
  scenery?: string
  duration_seconds?: number
  content?: string
  remark?: string
  scenario_expectations?: string
  sound?: string
  camera_angle?: string
  movement_mirror?: string
  camera_support?: string
  focal_length?: number
}

// 模版信息结构
export interface TemplateInfo {
  id: string
  name: string
  isDefault: boolean
  isReadonly: boolean
  isDeleted?: boolean
  deletedAt?: string
  columnConfig: Array<{ key: string; label: string; width: number }>
  templateData: TemplateItem[]
  created_at?: string
  updated_at?: string
}

export const useTemplatesStore = defineStore('templates', () => {
  // 模版列表
  const templates = ref<TemplateInfo[]>([])

  // 当前选中的模版
  const currentTemplate = ref<string>('')

  // 计算属性：当前模版信息
  const currentTemplateInfo = computed(() => {
    return templates.value.find(t => t.id === currentTemplate.value) || templates.value[0]
  })

  // 计算属性：用户自定义模版（排除Default和已删除的）
  const userTemplates = computed(() => {
    return templates.value.filter(t => !t.isDefault && !t.isDeleted)
  })

  // 计算属性：所有模版（按创建时间排序，Default在前，排除已删除的）
  const allTemplates = computed(() => {
    const sorted = [...templates.value.filter(t => !t.isDeleted)]
    return sorted.sort((a, b) => {
      if (a.isDefault) return -1
      if (b.isDefault) return 1
      return new Date(b.created_at || 0).getTime() - new Date(a.created_at || 0).getTime()
    })
  })

  // 计算属性：已删除的模版（为回收站功能准备）
  const deletedTemplates = computed(() => {
    return templates.value.filter(t => t.isDeleted)
  })

  // 选择模版
  const selectTemplate = (templateId: string) => {
    const template = templates.value.find(t => t.id === templateId)
    if (template) {
      currentTemplate.value = templateId
    }
  }

  // 获取当前选中的完整模板对象
  const currentTemplateObject = computed(() => {
    if (!currentTemplate.value) return null
    return templates.value.find(t => t.id === currentTemplate.value) || null
  })

  // 创建新模版
  const createNewTemplate = (name: string) => {
    // 检查模版名是否已存在
    const existingTemplate = templates.value.find(t => t.name.toLowerCase() === name.toLowerCase())
    if (existingTemplate) {
      throw new Error('A template with this name already exists!')
    }

    // 创建新模版（基于默认模版）
    const defaultTemplate = templates.value.find(t => t.isDefault)!
    const newTemplate: TemplateInfo = {
      id: `template_${Date.now()}`,
      name: name.trim(),
      isDefault: false,
      isReadonly: false,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
      columnConfig: JSON.parse(JSON.stringify(defaultTemplate.columnConfig)), // 深拷贝
      templateData: JSON.parse(JSON.stringify(defaultTemplate.templateData)) // 深拷贝
    }

    templates.value.push(newTemplate)
    currentTemplate.value = newTemplate.id
    return newTemplate
  }

  // 软删除模版
  const deleteTemplate = (templateId: string) => {
    const template = templates.value.find(t => t.id === templateId)
    if (template && !template.isDefault) {
      // 软删除：标记为已删除
      template.isDeleted = true
      template.deletedAt = new Date().toISOString()
      template.updated_at = new Date().toISOString()
      
      // 如果删除的是当前选中的模版，切换到Default模版
      if (currentTemplate.value === templateId) {
        currentTemplate.value = 'default'
      }
    }
  }

  // 恢复已删除的模版（为回收站功能准备）
  const restoreTemplate = (templateId: string) => {
    const template = templates.value.find(t => t.id === templateId)
    if (template && template.isDeleted) {
      template.isDeleted = false
      template.deletedAt = undefined
      template.updated_at = new Date().toISOString()
    }
  }

  // 永久删除模版（从回收站彻底删除）
  const permanentDeleteTemplate = (templateId: string) => {
    const template = templates.value.find(t => t.id === templateId)
    if (template && template.isDeleted) {
      const index = templates.value.findIndex(t => t.id === templateId)
      templates.value.splice(index, 1)
      
      // 如果删除的是当前选中的模版，切换到Default模版
      if (currentTemplate.value === templateId) {
        currentTemplate.value = 'default'
      }
    }
  }

  // 更新模版
  const updateTemplate = (templateId: string, updates: Partial<TemplateInfo>) => {
    const template = templates.value.find(t => t.id === templateId)
    if (template && !template.isReadonly) {
      Object.assign(template, updates)
      template.updated_at = new Date().toISOString()
    }
  }

  // 初始化用户模版（从后端获取）
  const initializeUserTemplates = async (userId?: string) => {
    try {
      console.log('initializeUserTemplates called with userId:', userId)
      // 从后端API获取用户的模版数据
      const { getTemplates } = await import('@/api/templates')
      console.log('About to call getTemplates API...')
      const response = await getTemplates('all')
      console.log('getTemplates API response:', response)
      
      if (response.code === 200) {
        // 完全清空现有模板，使用后端数据
        templates.value = []
        console.log('Cleared templates array, adding', response.data.length, 'templates')
        
        // 添加从后端获取的模板
        response.data.forEach((template: any) => {
          const templateInfo: TemplateInfo = {
            id: template.id.toString(),
            name: template.name,
            isDefault: template.is_system,
            isReadonly: template.is_system,
            created_at: template.created_at,
            updated_at: template.updated_at,
            columnConfig: template.column_config || [],
            templateData: [] // 模板不再存储镜头数据，只存储配置
          }
          templates.value.push(templateInfo)
          console.log('Added template:', templateInfo.name, 'is_system:', template.is_system)
        })
        
        // 自动选择第一个模板
        if (templates.value.length > 0 && !currentTemplate.value) {
          currentTemplate.value = templates.value[0].id
          console.log('Auto-selected first template:', templates.value[0].name)
        }
        
        console.log('Templates loaded from backend:', templates.value.length)
      } else {
        console.error('Failed to load templates, response code:', response.code)
      }
    } catch (error) {
      console.error('Failed to load templates from backend:', error)
    }
  }

  return {
    templates,
    currentTemplate,
    currentTemplateObject,
    currentTemplateInfo,
    userTemplates,
    allTemplates,
    deletedTemplates,
    selectTemplate,
    createNewTemplate,
    deleteTemplate,
    restoreTemplate,
    permanentDeleteTemplate,
    updateTemplate,
    initializeUserTemplates
  }
})
