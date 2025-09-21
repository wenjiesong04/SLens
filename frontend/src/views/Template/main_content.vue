<script setup lang="ts">
import { ref, onMounted, computed, onUnmounted, getCurrentInstance } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useTemplatesStore } from '@/stores/templates'
import { 
  getTemplates, createTemplate, updateTemplate, deleteTemplate, 
  cloneTemplate, setDefaultTemplate, getDefaultTemplate,
  type TemplateDTO, type CreateTemplateRequest, type UpdateTemplateRequest 
} from '@/api/templates'
import { useUserStore } from '@/stores/user'
import { uploadLensImage } from '@/utils/media'

// 模版数据结构
interface TemplateItem {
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
interface TemplateInfo {
  id: string
  name: string
  isDefault: boolean
  isReadonly: boolean
  columnConfig: Array<{ key: string; label: string; width: number; visible: boolean }>
  templateData: TemplateItem[]
}

// 默认列配置
const DEFAULT_COLUMN_CONFIG = [
  { key: 'storyboard', label: 'Storyboard', width: 120, visible: true },
  { key: 'reference', label: 'Reference', width: 120, visible: true },
  { key: 'scenery', label: 'Scenery', width: 140, visible: true },
  { key: 'duration', label: 'Duration(s)', width: 100, visible: true },
  { key: 'content', label: 'Content', width: 150, visible: true },
  { key: 'remark', label: 'Remark', width: 150, visible: true },
  { key: 'scenario', label: 'Scenario', width: 150, visible: true },
  { key: 'sound', label: 'Sound', width: 120, visible: true },
  { key: 'cameraAngle', label: 'Camera Angle', width: 120, visible: true },
  { key: 'movement', label: 'Movement', width: 120, visible: true },
  { key: 'support', label: 'Support', width: 120, visible: true },
  { key: 'focalLength', label: 'Focal Length(mm)', width: 140, visible: true }
]

// 使用模板store和用户store
const templatesStore = useTemplatesStore()
const userStore = useUserStore()

// 模板数据
const templates = ref<TemplateDTO[]>([])
const loading = ref(false)
const saving = ref(false)
const hasUnsavedChanges = ref(false)

// 从store获取当前选中的模板
const currentTemplate = computed(() => templatesStore.currentTemplateObject)

// 计算属性：当前模版信息
const currentTemplateInfo = computed(() => {
  if (!currentTemplate.value) {
    return {
      id: 'default',
      name: 'Default Template',
      isDefault: true,
      isReadonly: true,
      columnConfig: DEFAULT_COLUMN_CONFIG,
      templateData: []
    }
  }

  return {
    id: currentTemplate.value.id.toString(),
    name: currentTemplate.value.name || 'Unnamed Template',
    isDefault: currentTemplate.value.isDefault,
    isReadonly: currentTemplate.value.isReadonly,
    columnConfig: currentTemplate.value.columnConfig || DEFAULT_COLUMN_CONFIG,
    templateData: [] // 模板不再存储镜头数据，只存储配置
  }
})

// 模版数据 - 显示一行示例数据作为参考
const templateData = computed(() => [
  {
    id: 1,
    order_index: 1,
    lens_no: '1',
    storyboard_image: '',
    reference_image: '',
    scenery: 'MS',
    duration_seconds: 5,
    content: 'Example shot content',
    remark: 'Example remark',
    scenario_expectations: 'Example scenario',
    sound: 'Example sound',
    camera_angle: 'EYE',
    movement_mirror: 'STATIC',
    camera_support: 'TRIPOD',
    focal_length: 50
  }
])

// 列配置
const columnConfig = computed(() => currentTemplateInfo.value?.columnConfig || [])

// 列配置处理函数
const ensureColumnConfig = (config: any[]) => {
  return config.map(col => ({
    key: col.key,
    label: col.label,
    width: col.width,
    visible: (col as any).visible || true
  }))
}

// 列宽管理
const columnWidths = computed(() => {
  const widths: Record<string, number> = {}
  columnConfig.value.forEach(col => {
    widths[col.key] = col.width
  })
  return widths
})

// 拖拽调整列宽
let isResizing = false
let currentColumn = ''
let startX = 0
let startWidth = 0

// ----- readonly message throttle -----
let lastReadonlyToast = 0
const instance = getCurrentInstance()
const showReadonlyMessage = () => {
  const now = Date.now()
  if (now - lastReadonlyToast < 1000) return

  // 使用全局的 $message 方法
  instance?.appContext.config.globalProperties.$message.warning('Default template cannot be modified! Please create a new template.')
  lastReadonlyToast = now
}

// 加载模板列表
const loadTemplates = async () => {
  loading.value = true
  try {
    // 使用store的initializeUserTemplates方法，确保正确传递用户ID
    await templatesStore.initializeUserTemplates(userStore.getCurrentUserId()?.toString() || '')
  } catch (error) {
    console.error('Failed to load templates:', error)
    ElMessage.error('Failed to load templates')
  } finally {
    loading.value = false
  }
}

// 保存模板
const saveTemplate = async () => {
  if (!currentTemplate.value || currentTemplate.value.isDefault) {
    showReadonlyMessage()
    return
  }

  saving.value = true
  try {
    const currentTemplateData = templateData.value[0]
    if (!currentTemplateData) {
      ElMessage.error('No template data to save')
      return
    }

    const updateData: UpdateTemplateRequest = {
      name: currentTemplate.value.name,
      description: '',
      column_config: ensureColumnConfig(currentTemplate.value.columnConfig),
      default_values: {}
    }

    const response = await updateTemplate(parseInt(currentTemplate.value.id), updateData)
    if (response.code === 200) {
      hasUnsavedChanges.value = false
      ElMessage.success('Template saved successfully!')
      // 重新加载模板列表
      await loadTemplates()
    } else {
      ElMessage.error('Failed to save template')
    }
  } catch (error) {
    console.error('Failed to save template:', error)
    ElMessage.error('Failed to save template')
  } finally {
    saving.value = false
  }
}

// 自动保存（防抖）
let saveTimeout: number | null = null
const autoSave = () => {
  if (currentTemplate.value?.isDefault) return
  
  hasUnsavedChanges.value = true
  
  if (saveTimeout) {
    clearTimeout(saveTimeout)
  }
  
  saveTimeout = setTimeout(() => {
    saveTemplate()
  }, 2000) // 2秒后自动保存
}

// 监听所有输入字段的变化
const handleFieldChange = () => {
  autoSave()
}

const startResize = (event: MouseEvent, column: string) => {
  if (currentTemplateInfo.value.isReadonly) {
    event.preventDefault()
    showReadonlyMessage()
    return
  }

  isResizing = true
  currentColumn = column
  startX = event.clientX
  startWidth = (columnWidths.value as any)[column] || 120

  document.addEventListener('mousemove', handleResize)
  document.addEventListener('mouseup', stopResize)
  event.preventDefault()
}

const handleResize = (event: MouseEvent) => {
  if (!isResizing) return

  const deltaX = event.clientX - startX
  const newWidth = Math.max(80, startWidth + deltaX) // 最小宽度80px

  // 更新列宽（临时更新，不保存到后端）
  const template = templatesStore.templates.find(t => t.id === templatesStore.currentTemplate)
  if (template) {
    const column = template.columnConfig.find(col => col.key === currentColumn)
    if (column) {
      column.width = newWidth
    }
  }
}

const stopResize = async () => {
  isResizing = false
  
  // 保存列宽更改到后端
  if (currentColumn && currentTemplate.value) {
    try {
      const template = templatesStore.templates.find(t => t.id === templatesStore.currentTemplate)
      if (template) {
        const column = template.columnConfig.find(col => col.key === currentColumn)
        if (column) {
          const newColumnConfig = ensureColumnConfig(template.columnConfig.map(col => 
            col.key === currentColumn ? { ...col, width: column.width } : col
          ))

          const { updateTemplate } = await import('@/api/templates')
          const response = await updateTemplate(parseInt(currentTemplate.value.id), {
            column_config: newColumnConfig
          })

          if (response.code === 200) {
            // 重新加载模板列表以获取最新数据
            await templatesStore.initializeUserTemplates(userStore.getCurrentUserId()?.toString() || '')
          }
        }
      }
    } catch (error) {
      console.error('Failed to save column width:', error)
    }
  }
  
  currentColumn = ''
  document.removeEventListener('mousemove', handleResize)
  document.removeEventListener('mouseup', stopResize)
}

// 列拖拽相关变量
const draggedColumn = ref<string | null>(null)
const draggedColumnIndex = ref<number>(-1)

// 列拖拽处理函数
const handleColumnDragStart = (event: DragEvent, columnKey: string, index: number) => {
  if (currentTemplateInfo.value.isReadonly) {
    event.preventDefault()
    showReadonlyMessage()
    return
  }

  draggedColumn.value = columnKey
  draggedColumnIndex.value = index
  if (event.dataTransfer) {
    event.dataTransfer.effectAllowed = 'move'
    event.dataTransfer.setData('text/html', '')
  }

  // 添加拖拽样式
  const target = event.target as HTMLElement
  const headerCell = target.closest('.header-cell')
  if (headerCell) {
    headerCell.classList.add('column-dragging')
  }
}

const handleColumnDragEnd = () => {
  // 移除拖拽样式
  const draggingElements = document.querySelectorAll('.column-dragging')
  draggingElements.forEach(el => el.classList.remove('column-dragging'))

  draggedColumn.value = null
  draggedColumnIndex.value = -1
}

const handleColumnDragOver = (event: DragEvent) => {
  event.preventDefault()
  if (event.dataTransfer) {
    event.dataTransfer.dropEffect = 'move'
  }

  // 添加悬停样式
  const target = event.target as HTMLElement
  const headerCell = target.closest('.header-cell')
  if (headerCell && !headerCell.classList.contains('column-dragging')) {
    headerCell.classList.add('column-drag-over')
  }
}

const handleColumnDragLeave = (event: DragEvent) => {
  const target = event.target as HTMLElement
  const headerCell = target.closest('.header-cell')
  if (headerCell) {
    headerCell.classList.remove('column-drag-over')
  }
}

const handleColumnDrop = async (event: DragEvent, targetIndex: number) => {
  event.preventDefault()

  // 移除悬停样式
  const target = event.target as HTMLElement
  const headerCell = target.closest('.header-cell')
  if (headerCell) {
    headerCell.classList.remove('column-drag-over')
  }

  if (currentTemplateInfo.value.isReadonly) {
    showReadonlyMessage()
    return
  }

  if (draggedColumnIndex.value === -1 || draggedColumnIndex.value === targetIndex) {
    return
  }

  if (!currentTemplate.value) {
    ElMessage.error('No template selected')
    return
  }

  try {
    // 更新模版的列配置
    const template = templatesStore.templates.find(t => t.id === templatesStore.currentTemplate)
    if (!template) return

    const newColumnConfig = ensureColumnConfig([...template.columnConfig])
    const dragged = newColumnConfig[draggedColumnIndex.value]
    newColumnConfig.splice(draggedColumnIndex.value, 1)
    newColumnConfig.splice(targetIndex, 0, dragged)

    // 调用后端API更新模板
    const { updateTemplate } = await import('@/api/templates')
    const response = await updateTemplate(parseInt(currentTemplate.value.id), {
      column_config: newColumnConfig
    })

    if (response.code === 200) {
      // 重新加载模板列表以获取最新数据
            await templatesStore.initializeUserTemplates(userStore.getCurrentUserId()?.toString() || '')
      ElMessage.success('Column order updated successfully!')
    } else {
      ElMessage.error('Failed to update column order')
    }
  } catch (error: any) {
    console.error('Failed to update column order:', error)
    ElMessage.error(error.message || 'Failed to update column order')
  }
}

// 处理图片上传
const handleImageUpload = async (event: Event, itemId: number, field: 'storyboard_image' | 'reference_image') => {
  if (currentTemplateInfo.value.isReadonly) {
    showReadonlyMessage()
    return
  }

  const target = event.target as HTMLInputElement
  const file = target.files?.[0]
  if (file) {
    try {
      // 显示上传进度
      ElMessage.info('Uploading image...')
      
      // 使用后端上传API
      const result = await uploadLensImage(file, {
        user_id: userStore.getCurrentUserId() || undefined,
        project_id: undefined, // Template页面没有项目ID
        plan_id: undefined,    // Template页面没有计划ID
        lens_id: itemId,
        update_field: field
      })
      
      const item = templateData.value.find(item => item.id === itemId)
      if (item && result) {
        item[field] = result.url  // 存储文件URL而不是Base64
        ElMessage.success('Image uploaded successfully!')
      }
    } catch (error) {
      console.error('图片上传失败:', error)
      ElMessage.error('Image upload failed, please try again')
    }
  }
}

// 触发文件输入
const triggerFileInput = (itemId: number, field: 'storyboard_image' | 'reference_image') => {
  const inputId = `${field}-${itemId}`
  const input = document.getElementById(inputId) as HTMLInputElement
  if (input) {
    input.click()
  }
}

// 数字输入校验
const validateNumber = (value: string, item: TemplateItem, field: 'duration_seconds' | 'focal_length') => {
  if (currentTemplateInfo.value.isReadonly) {
    showReadonlyMessage()
    return
  }

  // 只允许数字和小数点
  const numericValue = value.replace(/[^0-9.]/g, '')

  // 确保只有一个小数点
  const parts = numericValue.split('.')
  if (parts.length > 2) {
    const validValue = parts[0] + '.' + parts.slice(1).join('')
    item[field] = validValue as any
  } else {
    item[field] = numericValue as any
  }

  // 如果输入非数字字符，显示提示
  if (value !== numericValue && value.length > 0) {
    ElMessage.warning('Only numbers are allowed')
  }
}

// 切换模版下拉列表显示
const toggleTemplateDropdown = () => {
  showTemplateDropdown.value = !showTemplateDropdown.value
}

// 选择模版
const selectTemplate = async (templateId: string) => {
  const template = templatesStore.templates.find(t => t.id === templateId)
  if (template) {
    templatesStore.currentTemplate = templateId
    showTemplateDropdown.value = false
    ElMessage.success(`Loaded template: ${template.name}`)
  }
}

// 点击外部关闭下拉列表
const closeDropdown = (event: Event) => {
  const target = event.target as HTMLElement
  if (!target.closest('.template-dropdown-container')) {
    showTemplateDropdown.value = false
  }
}

// 创建新模版
const createNewTemplate = () => {
  showCreateModal.value = true
  newTemplateName.value = ''
}

// 确认创建新模版
const confirmCreateTemplate = async () => {
  if (!newTemplateName.value.trim()) {
    ElMessage.error('Please enter a template name')
    return
  }

  try {
    const templateData: CreateTemplateRequest = {
      name: newTemplateName.value.trim(),
      description: 'A custom template for my projects'
    }

    const response = await createTemplate(templateData)
    if (response.code === 201) {
      showCreateModal.value = false
      newTemplateName.value = ''
      ElMessage.success(`Template "${newTemplateName.value}" created successfully!`)
      // 重新加载模板列表
      await loadTemplates()
      // 选择新创建的模板
      templatesStore.currentTemplate = response.data.id.toString()
    } else {
      ElMessage.error('Failed to create template')
    }
  } catch (error: any) {
    console.error('Failed to create template:', error)
    ElMessage.error(error.message || 'Failed to create template')
  }
}

// 取消创建模版
const cancelCreateTemplate = () => {
  showCreateModal.value = false
  newTemplateName.value = ''
}

// 删除当前模板
const deleteCurrentTemplate = () => {
  if (!currentTemplate.value) return
  
  if (currentTemplate.value.isDefault) {
    ElMessage.error('Cannot delete system templates!')
    return
  }
  
  templateToDelete.value = currentTemplate.value
  showDeleteModal.value = true
}

// 确认删除模板
const confirmDeleteTemplate = async () => {
  if (!templateToDelete.value) return

  try {
    const response = await deleteTemplate(templateToDelete.value.id)
    if (response.code === 200) {
      showDeleteModal.value = false
      templateToDelete.value = null
      ElMessage.success('Template deleted successfully!')
      // 重新加载模板列表
      await loadTemplates()
      // 选择第一个可用模板
      if (templatesStore.templates.length > 0) {
        templatesStore.currentTemplate = templatesStore.templates[0].id
      } else {
        templatesStore.currentTemplate = ''
      }
    } else {
      ElMessage.error('Failed to delete template')
    }
  } catch (error: any) {
    console.error('Failed to delete template:', error)
    ElMessage.error(error.message || 'Failed to delete template')
  }
}

// 取消删除模板
const cancelDeleteTemplate = () => {
  showDeleteModal.value = false
  templateToDelete.value = null
}

// 检查是否可编辑
const isEditable = computed(() => !currentTemplateInfo.value.isReadonly)

// Popover 标题和内容
const popoverTitle = computed(() =>
  currentTemplateInfo.value.isReadonly ? 'About the Default Template' : 'About Templates'
)

const popoverContent = computed(() =>
  currentTemplateInfo.value.isReadonly
    ? `This preset is read-only. Use it as a reference layout.
To customize columns or fields, please create a new template.`
    : `Arrange columns to match your workflow. Add, rename, or remove fields.
Drag to reorder columns and drag edges to resize. Changes are saved to this template.`
)

// 模态框状态
const showCreateModal = ref(false)
const newTemplateName = ref('')
const showTemplateDropdown = ref(false)
const showDeleteModal = ref(false)
const templateToDelete = ref<any>(null)

// 悬停行ID
const hoveredRowId = ref<number | null>(null)

// 悬停列ID
const hoveredColumnId = ref<string | null>(null)

// 编辑列标题状态
const editingColumnId = ref<string | null>(null)
const editingColumnName = ref('')

// 显示添加按钮
const showAddButtons = (itemId: number) => {
  hoveredRowId.value = itemId
}

// 隐藏添加按钮
const hideAddButtons = (itemId: number) => {
  hoveredRowId.value = null
}

// 显示列添加按钮
const showColumnAddButtons = (columnKey: string) => {
  hoveredColumnId.value = columnKey
}

// 隐藏列添加按钮
const hideColumnAddButtons = (columnKey: string) => {
  hoveredColumnId.value = null
}

// 添加列
const addColumn = async (position: 'before' | 'after', targetColumnKey: string) => {
  if (currentTemplateInfo.value.isReadonly) {
    showReadonlyMessage()
    return
  }

  if (!currentTemplate.value) {
    ElMessage.error('No template selected')
    return
  }

  try {
    const template = templatesStore.templates.find(t => t.id === templatesStore.currentTemplate)
    if (!template) return

    const targetIndex = template.columnConfig.findIndex(col => col.key === targetColumnKey)
    if (targetIndex === -1) return

    const newColumnKey = `field_${Date.now()}`
    const newColumn = {
      key: newColumnKey,
      label: 'New Field',
      width: 120,
      visible: true
    }

    const insertIndex = position === 'before' ? targetIndex : targetIndex + 1
    const newColumnConfig = ensureColumnConfig([...template.columnConfig])
    newColumnConfig.splice(insertIndex, 0, newColumn)

    // 调用后端API更新模板
    const { updateTemplate } = await import('@/api/templates')
    const response = await updateTemplate(parseInt(currentTemplate.value.id), {
      column_config: newColumnConfig
    })

    if (response.code === 200) {
      // 重新加载模板列表以获取最新数据
            await templatesStore.initializeUserTemplates(userStore.getCurrentUserId()?.toString() || '')
      // 开始编辑新列的标题
      editingColumnId.value = newColumnKey
      editingColumnName.value = 'New Field'
      ElMessage.success('Column added successfully!')
    } else {
      ElMessage.error('Failed to add column')
    }
  } catch (error: any) {
    console.error('Failed to add column:', error)
    ElMessage.error(error.message || 'Failed to add column')
  }
}

// 删除列
const deleteColumn = async (columnKey: string) => {
  if (currentTemplateInfo.value.isReadonly) {
    showReadonlyMessage()
    return
  }

  if (!currentTemplate.value) {
    ElMessage.error('No template selected')
    return
  }

  try {
    const template = templatesStore.templates.find(t => t.id === templatesStore.currentTemplate)
    if (!template) return

    const columnIndex = template.columnConfig.findIndex(col => col.key === columnKey)
    if (columnIndex === -1) return

    const newColumnConfig = ensureColumnConfig([...template.columnConfig])
    newColumnConfig.splice(columnIndex, 1)

    // 调用后端API更新模板
    const { updateTemplate } = await import('@/api/templates')
    const response = await updateTemplate(parseInt(currentTemplate.value.id), {
      column_config: newColumnConfig
    })

    if (response.code === 200) {
      // 重新加载模板列表以获取最新数据
            await templatesStore.initializeUserTemplates(userStore.getCurrentUserId()?.toString() || '')
      ElMessage.success('Column deleted successfully!')
    } else {
      ElMessage.error('Failed to delete column')
    }
  } catch (error: any) {
    console.error('Failed to delete column:', error)
    ElMessage.error(error.message || 'Failed to delete column')
  }
}

// 开始编辑列标题
const startEditColumnName = (columnKey: string, currentName: string) => {
  if (currentTemplateInfo.value.isReadonly) {
    showReadonlyMessage()
    return
  }

  editingColumnId.value = columnKey
  editingColumnName.value = currentName
}

// 确认编辑列标题
const confirmEditColumnName = async () => {
  if (!editingColumnId.value) return

  if (!currentTemplate.value) {
    ElMessage.error('No template selected')
    return
  }

  try {
    const template = templatesStore.templates.find(t => t.id === templatesStore.currentTemplate)
    if (!template) return

    const column = template.columnConfig.find(col => col.key === editingColumnId.value)
    if (!column) return

    const newLabel = editingColumnName.value.trim() || 'Field'
    const newColumnConfig = template.columnConfig.map(col => 
      col.key === editingColumnId.value ? { 
        key: col.key, 
        label: newLabel, 
        width: col.width, 
        visible: (col as any).visible || true 
      } : { 
        key: col.key, 
        label: col.label, 
        width: col.width, 
        visible: (col as any).visible || true 
      }
    )

    // 调用后端API更新模板
    const { updateTemplate } = await import('@/api/templates')
    const response = await updateTemplate(parseInt(currentTemplate.value.id), {
      column_config: newColumnConfig
    })

    if (response.code === 200) {
      // 重新加载模板列表以获取最新数据
            await templatesStore.initializeUserTemplates(userStore.getCurrentUserId()?.toString() || '')
      editingColumnId.value = null
      editingColumnName.value = ''
      ElMessage.success('Column name updated successfully!')
    } else {
      ElMessage.error('Failed to update column name')
    }
  } catch (error: any) {
    console.error('Failed to update column name:', error)
    ElMessage.error(error.message || 'Failed to update column name')
  }
}

// 取消编辑列标题
const cancelEditColumnName = () => {
  editingColumnId.value = null
  editingColumnName.value = ''
}

// 删除行
const deleteRow = (itemId: number) => {
  if (currentTemplateInfo.value.isReadonly) {
    showReadonlyMessage()
    return
  }

  const template = templatesStore.templates.find(t => t.id === templatesStore.currentTemplate)
  if (template) {
    const itemIndex = template.templateData.findIndex(item => item.id === itemId)
    if (itemIndex !== -1) {
      template.templateData.splice(itemIndex, 1)
      ElMessage.success('Row deleted successfully!')
    }
  }
}

// 在指定行上方添加新行
const addRowAbove = (targetItemId: number) => {
  if (currentTemplateInfo.value.isReadonly) {
    showReadonlyMessage()
    return
  }

  const template = templatesStore.templates.find(t => t.id === templatesStore.currentTemplate)
  if (template) {
    const targetIndex = template.templateData.findIndex(item => item.id === targetItemId)
    if (targetIndex !== -1) {
      const newItem: TemplateItem = {
        id: Date.now(),
        order_index: targetIndex + 1,
        lens_no: `${template.templateData.length + 1}`,
        storyboard_image: '',
        reference_image: '',
        scenery: '',
        duration_seconds: 0,
        content: '',
        remark: '',
        scenario_expectations: '',
        sound: '',
        camera_angle: '',
        movement_mirror: '',
        camera_support: '',
        focal_length: 0
      }

      template.templateData.splice(targetIndex, 0, newItem)

      // 更新所有行的order_index
      template.templateData.forEach((item, index) => {
        item.order_index = index + 1
        item.lens_no = `${index + 1}`
      })

      ElMessage.success('Row added successfully!')
    }
  }
}

// 在指定行下方添加新行
const addRowBelow = (targetItemId: number) => {
  if (currentTemplateInfo.value.isReadonly) {
    showReadonlyMessage()
    return
  }

  const template = templatesStore.templates.find(t => t.id === templatesStore.currentTemplate)
  if (template) {
    const targetIndex = template.templateData.findIndex(item => item.id === targetItemId)
    if (targetIndex !== -1) {
      const newItem: TemplateItem = {
        id: Date.now(),
        order_index: targetIndex + 2,
        lens_no: `${template.templateData.length + 1}`,
        storyboard_image: '',
        reference_image: '',
        scenery: '',
        duration_seconds: 0,
        content: '',
        remark: '',
        scenario_expectations: '',
        sound: '',
        camera_angle: '',
        movement_mirror: '',
        camera_support: '',
        focal_length: 0
      }

      template.templateData.splice(targetIndex + 1, 0, newItem)

      // 更新所有行的order_index
      template.templateData.forEach((item, index) => {
        item.order_index = index + 1
        item.lens_no = `${index + 1}`
      })

      ElMessage.success('Row added successfully!')
    }
  }
}

// 处理表格点击（Default模版检查）
const handleTableClick = (event: Event) => {
  if (!currentTemplateInfo.value.isReadonly) return
  event.preventDefault()
  event.stopPropagation()
  showReadonlyMessage()
  return false
}

// 处理单元格点击（只读检查）
const handleCellClick = (event: Event) => {
  if (!currentTemplateInfo.value.isReadonly) return false
  event.preventDefault()
  event.stopPropagation()
  showReadonlyMessage()
  return false
}

onMounted(async () => {
  console.log('Template component mounted successfully!')
  // 添加点击外部关闭下拉列表的事件监听
  document.addEventListener('click', closeDropdown)
  
  // 加载模板数据
  await loadTemplates()
})

// 组件卸载时移除事件监听
onUnmounted(() => {
  document.removeEventListener('click', closeDropdown)
  
  // 清理保存定时器
  if (saveTimeout) {
    clearTimeout(saveTimeout)
  }
})
</script>

<template>
  <div class="template_main_content">
    <div class="template_head" aria-label="Process navigation">
      <div class="card_head_left">
        <!-- Template Name -->
        <b class="template_name">{{ currentTemplateInfo.name }}</b>
      </div>

      <div class="card_head_right">
        <el-button type="primary" plain class="custom-pink-button" @click="createNewTemplate">
          <span class="qa_icon" aria-hidden="true">
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="currentColor" class="button_icon">
              <path d="M8.75 3.75a.75.75 0 0 0-1.5 0v3.5h-3.5a.75.75 0 0 0 0 1.5h3.5v3.5a.75.75 0 0 0 1.5 0v-3.5h3.5a.75.75 0 0 0 0-1.5h-3.5v-3.5Z"/>
            </svg>
          </span>
          New Template
        </el-button>

        <div class="template-dropdown-container" style="position: relative;">
          <el-button type="primary" plain class="custom-blue-button" style="margin-left: 0.5vh" @click="toggleTemplateDropdown">
            <span class="qa_icon" aria-hidden="true">
              <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20" fill="currentColor" class="button_icon">
                <path fill-rule="evenodd" d="M15.988 3.012A2.25 2.25 0 0 1 18 5.25v6.5A2.25 2.25 0 0 1 15.75 14H13.5V7A2.5 2.5 0 0 0 11 4.5H8.128a2.252 2.252 0 0 1 1.884-1.488A2.25 2.25 0 0 1 12.25 1h1.5a2.25 2.25 0 0 1 2.238 2.012ZM11.5 3.25a.75.75 0 0 1 .75-.75h1.5a.75.75 0 0 1 .75.75v.25h-3v-.25Z" clip-rule="evenodd" />
                <path fill-rule="evenodd" d="M2 7a1 1 0 0 1 1-1h8a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1V7Zm2 3.25a.75.75 0 0 1 .75-.75h4.5a.75.75 0 0 1 0 1.5h-4.5a.75.75 0 0 1-.75-.75Zm0 3.5a.75.75 0 0 1 .75-.75h4.5a.75.75 0 0 1 0 1.5h-4.5a.75.75 0 0 1-.75-.75Z" clip-rule="evenodd" />
              </svg>
            </span>
            Select Template
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20" fill="currentColor" class="dropdown-arrow" :class="{ 'rotated': showTemplateDropdown }">
              <path fill-rule="evenodd" d="M5.23 7.21a.75.75 0 011.06.02L10 11.168l3.71-3.938a.75.75 0 111.08 1.04l-4.25 4.5a.75.75 0 01-1.08 0l-4.25-4.5a.75.75 0 01.02-1.06z" clip-rule="evenodd" />
            </svg>
          </el-button>

          <!-- Dropdown List -->
          <div v-if="showTemplateDropdown" class="template-dropdown" @click.stop>
            <div class="dropdown-list">
              <div
                v-for="template in templatesStore.templates"
                :key="template.id"
                class="dropdown-item"
                :class="{ 'active': template.id === templatesStore.currentTemplate }"
                @click="selectTemplate(template.id)"
              >
                <div class="template-info">
                  <span class="template-name">{{ template.name || 'Unnamed Template' }}</span>
                  <span v-if="template.isDefault" class="default-badge">System</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div class="template_design">
      <div class="template_design_head">
        <b class="content_title" style="font-size: 23px">Storyboard Template</b>

        <el-popover
          class="box-item"
          :title="popoverTitle"
          :content="popoverContent"
          placement="top-start"
          :width="360"
        >
          <template #reference>
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="currentColor" class="size-4 icon">
              <path fill-rule="evenodd" d="M15 8A7 7 0 1 1 1 8a7 7 0 0 1 14 0Zm-6 3.5a1 1 0 1 1-2 0 1 1 0 0 1 2 0ZM7.293 5.293a1 1 0 1 1 .99 1.667c-.459.134-1.033.566-1.033 1.29v.25a.75.75 0 1 0 1.5 0v-.115a2.5 2.5 0 1 0-2.518-4.153.75.75 0 1 0 1.061 1.06Z" clip-rule="evenodd"/>
            </svg>
          </template>
        </el-popover>
      </div>

      <div class="template_design_table">
        <!-- Template Table Container -->
        <div class="shot-table-container" @click.capture="handleTableClick">
          <div class="table-wrapper">
            <!-- Fixed Columns Section -->
            <div class="fixed-columns">
              <!-- Fixed Column Header -->
              <div class="fixed-header">
                <div class="header-cell fixed-cell">Order</div>
                <div class="header-cell fixed-cell">Shot No</div>
              </div>

              <!-- Fixed Column Content - Single Row Example -->
              <div class="fixed-body">
                <div
                  v-for="(item, index) in templateData"
                  :key="item.id"
                  class="fixed-row template-row"
                >
                  <!-- Sort and Delete Buttons -->
                  <div class="cell fixed-cell action-buttons">
                    <div class="drag-handle" @click="isEditable ? null : showReadonlyMessage()">
                      <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="currentColor" class="drag-icon">
                        <path d="M2 3a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v1a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1V3zm0 4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v1a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1V7zm0 4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v1a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1v-1z"/>
                      </svg>
                    </div>
                    <div class="delete-button" @click="showReadonlyMessage()" title="Example row - cannot be deleted">
                      <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20" fill="currentColor" class="delete-icon">
                        <path fill-rule="evenodd" d="M8.75 1A2.75 2.75 0 0 0 6 3.75v.443c-.795.077-1.584.176-2.365.298a.75.75 0 1 0 .23 1.482l.149-.022.841 10.518A2.75 2.75 0 0 0 7.596 19h4.807a2.75 2.75 0 0 0 2.742-2.53l.841-10.52.149.023a.75.75 0 0 0 .23-1.482A41.03 41.03 0 0 0 14 4.193V3.75A2.75 2.75 0 0 0 11.25 1h-2.5ZM10 4c.84 0 1.673.025 2.5.075V3.75c0-.69-.56-1.25-1.25-1.25h-2.5c-.69 0-1.25.56-1.25 1.25v.325C8.327 4.025 9.16 4 10 4ZM8.58 7.72a.75.75 0 0 0-1.5.06l.3 7.5a.75.75 0 1 0 1.5-.06l-.3-7.5Zm4.34.06a.75.75 0 1 0-1.5-.06l-.3 7.5a.75.75 0 1 0 1.5.06l.3-7.5Z" clip-rule="evenodd" />
                      </svg>
                    </div>
                  </div>
                  <!-- Lens Number -->
                  <div class="cell fixed-cell lens-no-cell">
                    <!-- Lens Number Text -->
                    <div class="lens-no-content">
                      <span class="lens-no-text">{{ item.lens_no }}</span>
                    </div>
                  </div>
                </div>
              </div>
            </div>

            <!-- Scrollable Columns Section -->
            <div class="scrollable-columns">
              <!-- Scrollable Header -->
              <div class="scrollable-header">
                <div
                  v-for="(column, index) in columnConfig"
                  :key="column.key"
                  class="header-cell resizable"
                  :style="{ width: columnWidths[column.key as keyof typeof columnWidths] + 'px' }"
                  :draggable="isEditable"
                  @dragstart="handleColumnDragStart($event, column.key, index)"
                  @dragend="handleColumnDragEnd"
                  @dragover="handleColumnDragOver"
                  @dragleave="handleColumnDragLeave"
                  @drop="handleColumnDrop($event, index)"
                  @mouseenter="showColumnAddButtons(column.key)"
                  @mouseleave="hideColumnAddButtons(column.key)"
                >
                  <!-- Add Column Button Left -->
                  <div
                    v-if="hoveredColumnId === column.key && isEditable"
                    class="add-column-button add-column-left"
                    @click="addColumn('before', column.key)"
                    title="Add column to the left"
                  >
                    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="currentColor" class="add-icon">
                      <path d="M8.75 3.75a.75.75 0 0 0-1.5 0v3.5h-3.5a.75.75 0 0 0 0 1.5h3.5v3.5a.75.75 0 0 0 1.5 0v-3.5h3.5a.75.75 0 0 0 0-1.5h-3.5v-3.5Z"/>
                    </svg>
                  </div>

                  <!-- Column Title Content -->
                  <div class="column-title-container">
                    <!-- Edit Mode -->
                    <el-input
                      v-if="editingColumnId === column.key"
                      v-model="editingColumnName"
                      size="small"
                      class="column-name-input"
                      @blur="confirmEditColumnName"
                      @keyup.enter="confirmEditColumnName"
                      @keyup.escape="cancelEditColumnName"
                      ref="columnNameInput"
                    />
                    <!-- Display Mode -->
                    <span
                      v-else
                      class="column-title"
                      @dblclick="isEditable ? startEditColumnName(column.key, column.label) : showReadonlyMessage()"
                    >
                      {{ column.label }}
                    </span>

                    <!-- Delete Column Button -->
                    <div
                      v-if="hoveredColumnId === column.key && isEditable"
                      class="delete-column-button"
                      @click="deleteColumn(column.key)"
                      title="Delete this column"
                    >
                      <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20" fill="currentColor" class="delete-icon">
                        <path fill-rule="evenodd" d="M8.75 1A2.75 2.75 0 0 0 6 3.75v.443c-.795.077-1.584.176-2.365.298a.75.75 0 1 0 .23 1.482l.149-.022.841 10.518A2.75 2.75 0 0 0 7.596 19h4.807a2.75 2.75 0 0 0 2.742-2.53l.841-10.52.149.023a.75.75 0 0 0 .23-1.482A41.03 41.03 0 0 0 14 4.193V3.75A2.75 2.75 0 0 0 11.25 1h-2.5ZM10 4c.84 0 1.673.025 2.5.075V3.75c0-.69-.56-1.25-1.25-1.25h-2.5c-.69 0-1.25.56-1.25 1.25v.325C8.327 4.025 9.16 4 10 4ZM8.58 7.72a.75.75 0 0 0-1.5.06l.3 7.5a.75.75 0 1 0 1.5-.06l-.3-7.5Zm4.34.06a.75.75 0 1 0-1.5-.06l-.3 7.5a.75.75 0 1 0 1.5.06l.3-7.5Z" clip-rule="evenodd" />
                      </svg>
                    </div>
                  </div>

                  <!-- Add Column Button Right -->
                  <div
                    v-if="hoveredColumnId === column.key && isEditable"
                    class="add-column-button add-column-right"
                    @click="addColumn('after', column.key)"
                    title="Add column to the right"
                  >
                    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="currentColor" class="add-icon">
                      <path d="M8.75 3.75a.75.75 0 0 0-1.5 0v3.5h-3.5a.75.75 0 0 0 0 1.5h3.5v3.5a.75.75 0 0 0 1.5 0v-3.5h3.5a.75.75 0 0 0 0-1.5h-3.5v-3.5Z"/>
                    </svg>
                  </div>

                  <div class="resize-handle" @mousedown="isEditable ? startResize($event, column.key) : showReadonlyMessage()"></div>
                </div>
              </div>

              <!-- Scrollable Content - Single Row Example -->
              <div class="scrollable-body">
                <div
                  v-for="(item, index) in templateData"
                  :key="item.id"
                  class="scrollable-row template-row"
                >
                  <!-- Dynamic Rendered Columns -->
                  <template v-for="column in columnConfig" :key="column.key">
                    <!-- Storyboard -->
                    <div v-if="column.key === 'storyboard'" class="cell image-cell" :style="{ width: columnWidths[column.key as keyof typeof columnWidths] + 'px' }">
                      <div v-if="item.storyboard_image" class="image-preview">
                        <img :src="item.storyboard_image" alt="Storyboard" />
                      </div>
                      <div v-else class="image-placeholder" @click="showReadonlyMessage()">
                        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="currentColor" class="plus-icon">
                          <path d="M8.75 3.75a.75.75 0 0 0-1.5 0v3.5h-3.5a.75.75 0 0 0 0 1.5h3.5v3.5a.75.75 0 0 0 1.5 0v-3.5h3.5a.75.75 0 0 0 0-1.5h-3.5v-3.5Z"/>
                        </svg>
                      </div>
                    </div>

                    <!-- Reference -->
                    <div v-else-if="column.key === 'reference'" class="cell image-cell" :style="{ width: columnWidths[column.key as keyof typeof columnWidths] + 'px' }">
                      <div v-if="item.reference_image" class="image-preview">
                        <img :src="item.reference_image" alt="Reference" />
                      </div>
                      <div v-else class="image-placeholder" @click="showReadonlyMessage()">
                        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="currentColor" class="plus-icon">
                          <path d="M8.75 3.75a.75.75 0 0 0-1.5 0v3.5h-3.5a.75.75 0 0 0 0 1.5h3.5v3.5a.75.75 0 0 0 1.5 0v-3.5h3.5a.75.75 0 0 0 0-1.5h-3.5v-3.5Z"/>
                        </svg>
                      </div>
                    </div>

                    <!-- Scenery -->
                    <div v-else-if="column.key === 'scenery'" class="cell" :style="{ width: columnWidths[column.key as keyof typeof columnWidths] + 'px' }">
                      <el-select v-model="item.scenery" placeholder="Enter content" size="small" class="borderless-select multiline-select" :disabled="true" @mousedown="showReadonlyMessage()">
                        <el-option label="Extreme Close-Up" value="ECU" />
                        <el-option label="Close-Up" value="CU" />
                        <el-option label="Medium Close-Up" value="MCU" />
                        <el-option label="Medium Close Shot" value="MCS" />
                        <el-option label="Medium Shot" value="MS" />
                        <el-option label="Medium Full Shot" value="MFS" />
                        <el-option label="Medium Long Shot" value="MLS" />
                        <el-option label="Long Shot" value="LS" />
                        <el-option label="Extreme Long Shot" value="ELS" />
                      </el-select>
                    </div>

                    <!-- Duration -->
                    <div v-else-if="column.key === 'duration'" class="cell" :style="{ width: columnWidths[column.key as keyof typeof columnWidths] + 'px' }">
                      <el-input
                        v-model="item.duration_seconds"
                        placeholder="Enter content"
                        size="small"
                        class="borderless-input number-input"
                        :disabled="true"
                        @mousedown="showReadonlyMessage()"
                      />
                    </div>

                    <!-- Content -->
                    <div v-else-if="column.key === 'content'" class="cell" :style="{ width: columnWidths[column.key as keyof typeof columnWidths] + 'px' }">
                      <el-input
                        v-model="item.content"
                        type="textarea"
                        placeholder="Enter content"
                        size="small"
                        :rows="1"
                        class="borderless-textarea" :disabled="true" @mousedown="showReadonlyMessage()"
                      />
                    </div>

                    <!-- Remark -->
                    <div v-else-if="column.key === 'remark'" class="cell" :style="{ width: columnWidths[column.key as keyof typeof columnWidths] + 'px' }">
                      <el-input
                        v-model="item.remark"
                        type="textarea"
                        placeholder="Enter content"
                        size="small"
                        :rows="1"
                        class="borderless-textarea" :disabled="true" @mousedown="showReadonlyMessage()"
                      />
                    </div>

                    <!-- Scenario Expectations -->
                    <div v-else-if="column.key === 'scenario'" class="cell" :style="{ width: columnWidths[column.key as keyof typeof columnWidths] + 'px' }">
                      <el-input
                        v-model="item.scenario_expectations"
                        type="textarea"
                        placeholder="Enter content"
                        size="small"
                        :rows="1"
                        class="borderless-textarea" :disabled="true" @mousedown="showReadonlyMessage()"
                      />
                    </div>

                    <!-- Sound -->
                    <div v-else-if="column.key === 'sound'" class="cell" :style="{ width: columnWidths[column.key as keyof typeof columnWidths] + 'px' }">
                      <el-input
                        v-model="item.sound"
                        type="textarea"
                        placeholder="Enter content"
                        size="small"
                        :rows="1"
                        class="borderless-textarea" :disabled="true" @mousedown="showReadonlyMessage()"
                      />
                    </div>

                    <!-- Camera Angle -->
                    <div v-else-if="column.key === 'cameraAngle'" class="cell" :style="{ width: columnWidths[column.key as keyof typeof columnWidths] + 'px' }">
                      <el-select v-model="item.camera_angle" placeholder="Enter content" size="small" class="borderless-select multiline-select" :disabled="true" @mousedown="showReadonlyMessage()">
                        <el-option label="Eye Level" value="EYE" />
                        <el-option label="High Angle" value="HIGH" />
                        <el-option label="Low Angle" value="LOW" />
                        <el-option label="Dutch Angle" value="DUTCH" />
                        <el-option label="Over The Shoulder" value="OTS" />
                        <el-option label="Bird's Eye" value="BIRD" />
                      </el-select>
                    </div>

                    <!-- Camera Movement -->
                    <div v-else-if="column.key === 'movement'" class="cell" :style="{ width: columnWidths[column.key as keyof typeof columnWidths] + 'px' }">
                      <el-select v-model="item.movement_mirror" placeholder="Enter content" size="small" class="borderless-select multiline-select" :disabled="true" @mousedown="showReadonlyMessage()">
                        <el-option label="Static" value="STATIC" />
                        <el-option label="Pan" value="PAN" />
                        <el-option label="Tilt" value="TILT" />
                        <el-option label="Truck" value="TRUCK" />
                        <el-option label="Pedestal" value="PEDESTAL" />
                        <el-option label="Dolly" value="DOLLY" />
                        <el-option label="Zoom" value="ZOOM" />
                        <el-option label="Follow" value="FOLLOW" />
                        <el-option label="Pull Back" value="PULL_BACK" />
                        <el-option label="Arc" value="ARC" />
                        <el-option label="Tracking" value="TRACKING" />
                      </el-select>
                    </div>

                    <!-- Camera Support -->
                    <div v-else-if="column.key === 'support'" class="cell" :style="{ width: columnWidths[column.key as keyof typeof columnWidths] + 'px' }">
                      <el-select v-model="item.camera_support" placeholder="Enter content" size="small" class="borderless-select multiline-select" :disabled="true" @mousedown="showReadonlyMessage()">
                        <el-option label="Tripod" value="TRIPOD" />
                        <el-option label="Dolly" value="DOLLY" />
                        <el-option label="Handheld" value="HANDHELD" />
                        <el-option label="Gimbal" value="GIMBAL" />
                        <el-option label="Drone" value="DRONE" />
                        <el-option label="Crane" value="CRANE" />
                      </el-select>
                    </div>

                    <!-- Focal Length -->
                    <div v-else-if="column.key === 'focalLength'" class="cell" :style="{ width: columnWidths[column.key as keyof typeof columnWidths] + 'px' }">
                      <el-input
                        v-model="item.focal_length"
                        placeholder="Enter content"
                        size="small"
                        class="borderless-input number-input" :disabled="true" @mousedown="showReadonlyMessage()"
                      />
                    </div>

                    <!-- Dynamic Columns (Newly Added Columns) -->
                    <div v-else class="cell" :style="{ width: columnWidths[column.key as keyof typeof columnWidths] + 'px' }">
                      <el-input
                        v-model="(item as any)[column.key]"
                        placeholder="Enter content"
                        size="small"
                        class="borderless-input"
                        :disabled="true"
                        @mousedown="showReadonlyMessage()"
                      />
                    </div>
                  </template>
                </div>
              </div>
            </div>
          </div>
        </div>

      </div>
    </div>

    <div class="template_footer">
      <el-button type="primary" plain class="custom-green-button" 
                  :disabled="!currentTemplate || currentTemplate.isDefault" 
                  :loading="saving" @click="saveTemplate">
        <span class="qa_icon" aria-hidden="true">
          <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20" fill="currentColor" class="button_icon">
            <path fill-rule="evenodd" d="M4.25 2A2.25 2.25 0 0 0 2 4.25v11.5A2.25 2.25 0 0 0 4.25 18h11.5A2.25 2.25 0 0 0 18 15.75V4.25A2.25 2.25 0 0 0 15.75 2H4.25ZM6 13.25V3.5h8v9.75a.75.75 0 0 1-1.064.681L10 12.576l-2.936 1.355A.75.75 0 0 1 6 13.25Z" clip-rule="evenodd" />
          </svg>
        </span>
        {{ saving ? 'Saving...' : 'Save' }}
        <span v-if="hasUnsavedChanges" class="unsaved-indicator">●</span>
      </el-button>

      <el-button type="primary" plain class="custom-grey-button" 
                  :disabled="!currentTemplate || currentTemplate.isDefault" 
                  @click="deleteCurrentTemplate">
        <span class="qa_icon" aria-hidden="true">
          <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20" fill="currentColor" class="button_icon">
            <path fill-rule="evenodd" d="M8.75 1A2.75 2.75 0 0 0 6 3.75v.443c-.795.077-1.584.176-2.365.298a.75.75 0 1 0 .23 1.482l.149-.022.841 10.518A2.75 2.75 0 0 0 7.596 19h4.807a2.75 2.75 0 0 0 2.742-2.53l.841-10.52.149.023a.75.75 0 0 0 .23-1.482A41.03 41.03 0 0 0 14 4.193V3.75A2.75 2.75 0 0 0 11.25 1h-2.5ZM10 4c.84 0 1.673.025 2.5.075V3.75c0-.69-.56-1.25-1.25-1.25h-2.5c-.69 0-1.25.56-1.25 1.25v.325C8.327 4.025 9.16 4 10 4ZM8.58 7.72a.75.75 0 0 0-1.5.06l.3 7.5a.75.75 0 1 0 1.5-.06l-.3-7.5Zm4.34.06a.75.75 0 1 0-1.5-.06l-.3 7.5a.75.75 0 1 0 1.5.06l.3-7.5Z" clip-rule="evenodd" />
          </svg>
        </span>
        Delete
      </el-button>
    </div>
  </div>

  <!-- Create New Template Modal -->
  <div v-if="showCreateModal" class="modal-overlay" @click="cancelCreateTemplate">
    <div class="modal-content" @click.stop>
      <div class="modal-header">
        <h3>Create New Template</h3>
        <button class="close-button" @click="cancelCreateTemplate">
          <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20" fill="currentColor">
            <path d="M6.28 5.22a.75.75 0 00-1.06 1.06L8.94 10l-3.72 3.72a.75.75 0 101.06 1.06L10 11.06l3.72 3.72a.75.75 0 101.06-1.06L11.06 10l3.72-3.72a.75.75 0 00-1.06-1.06L10 8.94 6.28 5.22z" />
          </svg>
        </button>
      </div>
      <div class="modal-body">
        <p class="modal-description">Please enter a name for the new template:</p>
        <el-input
          v-model="newTemplateName"
          placeholder="Enter template name"
          size="large"
          class="template-name-input"
          @keyup.enter="confirmCreateTemplate"
        />
      </div>
      <div class="modal-footer">
        <el-button @click="cancelCreateTemplate" class="cancel-button">
          Cancel
        </el-button>
        <el-button type="primary" @click="confirmCreateTemplate" class="create-button">
          Create
        </el-button>
      </div>
    </div>
  </div>

  <!-- Delete Template Confirmation Modal -->
  <div v-if="showDeleteModal" class="modal-overlay" @click="cancelDeleteTemplate">
    <div class="modal-content" @click.stop>
      <div class="modal-header">
        <h3>Delete Template</h3>
        <button class="close-button" @click="cancelDeleteTemplate">
          <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20" fill="currentColor">
            <path d="M6.28 5.22a.75.75 0 00-1.06 1.06L8.94 10l-3.72 3.72a.75.75 0 101.06 1.06L10 11.06l3.72 3.72a.75.75 0 101.06-1.06L11.06 10l3.72-3.72a.75.75 0 00-1.06-1.06L10 8.94 6.28 5.22z" />
          </svg>
        </button>
      </div>
      <div class="modal-body">
        <p class="modal-description">Are you sure you want to delete the template "{{ templateToDelete?.name }}"?</p>
        <p class="modal-info">The template will be moved to the trash and can be restored later.</p>
      </div>
      <div class="modal-footer">
        <el-button @click="cancelDeleteTemplate" class="cancel-button">
          Cancel
        </el-button>
        <el-button type="danger" @click="confirmDeleteTemplate" class="delete-button">
          Delete
        </el-button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.icon {
  display: flex;
  align-items: center;
  width: 2.5vh;
  height: 2.5vh;
  cursor: pointer;
}
.button_icon {
  width: 16px;
  height: 16px;
  fill: currentColor;
}
.template_name {
  color: #6b7280;
  font-size: 18px;
  cursor: default;
}

.template_main_content {
  min-height: 100%;
  background: #f5f6f8;
  border-radius: 15px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
  overflow: hidden;               /* clip inner corners to match parent radius */
  display: flex;                  /* create column layout for header/body/footer */
  flex-direction: column;
}
.template_head {
  width: 100%;
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  background-color: white;
  border-top-left-radius: 15px;
  border-top-right-radius: 15px;
  gap: 1vh;
  padding: 1.5vh 2vh;
  box-sizing: border-box;
  flex-wrap: wrap;
}
.card_head_left {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 1vh;
  flex: 1;
  min-width: 0;
}
.card_head_right {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 0.5vh;
  flex-shrink: 0;
}
.card_head_right .el-button {
  white-space: nowrap;
}

.custom-pink-button {
  background-color: #f59fc2 !important;
  border-color: #f59fc2 !important;
  color: white !important;
  border-radius: 10px !important;
}
.custom-pink-button:hover {
  background-color: #f472b6 !important;
  border-color: #f472b6 !important;
  color: white !important;
}
.custom-blue-button {
  background-color: #60a5fa !important;
  border-color: #60a5fa !important;
  color: white !important;
  border-radius: 10px !important;
}
.custom-blue-button:hover {
  background-color: #3b82f6 !important;
  border-color: #3b82f6 !important;
  color: white !important;
}
.custom-green-button {
  color: white !important;
  background-color: #5cb85c !important;
  border-color: #5cb85c !important;
  border-radius: 10px !important;
}
.custom-green-button:hover {
  color: white !important;
  background-color: #5daf34 !important;
  border-color: #5daf34 !important;
  border-radius: 10px !important;
}
.custom-grey-button {
  color: white !important;
  background-color: #9ca3af !important;
  border-color: #9ca3af !important;
  border-radius: 10px !important;
}
.custom-grey-button:hover {
  color: white !important;
  background-color: #6b7280 !important;
  border-color: #6b7280 !important;
  border-radius: 10px !important;
}

.unsaved-indicator {
  color: #ff6b6b;
  font-size: 12px;
  margin-left: 4px;
}

.template_design {
  flex: 1 1 auto;                 /* fill remaining space between head and footer */
  min-height: 0;                  /* allow flex child to shrink and enable scrolling */
  padding: 2vh;
  overflow: auto;                 /* scroll the content area, keep footer fixed */
}
.template_design_head {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 1vh;
}

.template_footer {
  margin: 0;
  padding: 0.5vh 2vh;
  background-color: white;
  border-bottom-left-radius: 15px;
  border-bottom-right-radius: 15px;
  position: sticky;               /* stick to the bottom edge of the visible container */
  bottom: 0;
  z-index: 2;                     /* stay above scrolling content if overlapping */
}

/* Template Table Styles */
.shot-table-container {
  background: white;
  border-radius: 12px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
  border: 1px solid #e0e0e0;
  max-height: 80vh;
  overflow: auto;
  position: relative;
}

/* Table Wrapper */
.table-wrapper {
  display: flex;
  min-height: 90px;
}

/* Fixed Columns Section */
.fixed-columns {
  position: sticky;
  left: 0;
  z-index: 20;
  border-right: 2px solid #e9ecef;
}

/* Fixed Column Header */
.fixed-header {
  display: grid;
  grid-template-columns: 60px 80px;
  background: #f8f9fa;
  border-bottom: 2px solid #e9ecef;
  font-weight: 600;
  color: #495057;
}

/* Fixed Column Content */
.fixed-body {
  min-height: 60px;
}

/* Fixed Rows */
.fixed-row {
  display: grid;
  grid-template-columns: 60px 80px;
  border-bottom: 1px solid #e9ecef;
  transition: background 0.2s;
}

.fixed-row:nth-child(odd) {
  background-color: white;
}

.fixed-row:nth-child(even) {
  background-color: #f8f9fa;
}

.fixed-row:hover {
  background: linear-gradient(90deg, #f3f8f6 0%, #f9fbfa 100%);
}

/* Template Row Special Styles */
.template-row {
  background: white !important;
}

.template-row:hover {
  background: linear-gradient(90deg, #f3f8f6 0%, #f9fbfa 100%) !important;
}

/* Scrollable Columns Section */
.scrollable-columns {
  flex: 1;
}

/* Scrollable Header */
.scrollable-header {
  display: flex;
  background: #f8f9fa;
  border-bottom: 2px solid #e9ecef;
  font-weight: 600;
  color: #495057;
}

/* Resizable Column Width */
.resizable {
  position: relative;
}

.resize-handle {
  position: absolute;
  right: 0;
  top: 0;
  bottom: 0;
  width: 4px;
  background: transparent;
  cursor: col-resize;
  z-index: 10;
}

.resize-handle:hover {
  background: #007bff;
}

.resize-handle:active {
  background: #0056b3;
}

/* Scrollable Content */
.scrollable-body {
  min-height: 60px;
}

/* Scrollable Rows */
.scrollable-row {
  display: flex;
  border-bottom: 1px solid #e9ecef;
  transition: background 0.2s;
}

.scrollable-row:nth-child(odd) {
  background-color: white;
}

.scrollable-row:nth-child(even) {
  background-color: #f8f9fa;
}

.scrollable-row:hover {
  background: linear-gradient(90deg, #f3f8f6 0%, #f9fbfa 100%);
}

/* Header Cell */
.header-cell {
  padding: 12px 8px;
  text-align: center;
  border-right: 1px solid #e9ecef;
  font-size: 14px;
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 80px;
  flex-shrink: 0;
}

.header-cell:last-child {
  border-right: none;
}

/* Fixed Cell */
.fixed-cell {
  border-right: 1px solid #e9ecef;
}

/* Cell */
.cell {
  padding: 12px 8px;
  border-right: 1px solid #e9ecef;
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 80px;
}

.cell:last-child {
  border-right: none;
}

/* Borderless Input Styles */
.borderless-input {
  width: 100%;
}

.borderless-input :deep(.el-input__wrapper) {
  border: none !important;
  box-shadow: none !important;
  background: transparent !important;
  padding: 0 !important;
}

.borderless-input :deep(.el-input__inner) {
  text-align: center;
  font-size: 12px;
  color: #6c757d;
  padding: 8px 4px;
  border-radius: 4px;
  transition: all 0.2s ease;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
}

.borderless-input :deep(.el-input__inner):focus {
  background-color: rgba(0, 0, 0, 0.05);
  color: #495057;
}

.borderless-input :deep(.el-input__inner)::placeholder {
  font-size: 11px;
  color: #adb5bd;
  text-align: center;
}

/* Borderless Textarea Styles */
.borderless-textarea {
  width: 100%;
}

.borderless-textarea :deep(.el-textarea__inner) {
  border: none !important;
  box-shadow: none !important;
  background: transparent !important;
  padding: 8px 4px !important;
  text-align: center;
  font-size: 12px;
  color: #6c757d;
  border-radius: 4px;
  transition: all 0.2s ease;
  resize: none;
  min-height: 40px;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  vertical-align: middle;
  line-height: 1.4;
}

.borderless-textarea :deep(.el-textarea__inner):focus {
  background-color: rgba(0, 0, 0, 0.05);
  color: #495057;
}

.borderless-textarea :deep(.el-textarea__inner)::placeholder {
  font-size: 11px;
  color: #adb5bd;
  text-align: center;
}

/* Borderless Select Styles */
.borderless-select {
  width: 100%;
}

.borderless-select :deep(.el-select__wrapper) {
  border: none !important;
  box-shadow: none !important;
  background: transparent !important;
  padding: 0 !important;
}

.borderless-select :deep(.el-select__placeholder) {
  text-align: center;
  font-size: 11px;
  color: #adb5bd;
}

.borderless-select :deep(.el-select__selected-item) {
  text-align: center;
  font-size: 12px;
  color: #495057;
}

.borderless-select :deep(.el-select__caret) {
  color: #adb5bd;
  font-size: 12px;
}

.borderless-select::placeholder {
  color: #adb5bd !important;
  opacity: 1;
}

/* Dropdown Menu Styles */
.borderless-select :deep(.el-select-dropdown) {
  border: none !important;
  box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.1) !important;
  border-radius: 4px !important;
}

.borderless-select :deep(.el-select-dropdown .el-option) {
  text-align: center;
  font-size: 12px;
  padding: 8px 12px;
}

.borderless-select :deep(.el-select-dropdown .el-option:hover) {
  background-color: #f5f7fa;
}

.borderless-select :deep(.el-select-dropdown .el-option.is-selected) {
  background-color: #e6f7ff;
  color: #1890ff;
}

/* Multiline Select Styles */
.multiline-select :deep(.el-select__selected-item) {
  white-space: normal;
  word-wrap: break-word;
  line-height: 1.2;
  max-height: 40px;
  overflow: hidden;
  text-overflow: ellipsis;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  line-clamp: 2;
  -webkit-box-orient: vertical;
}

/* Action Buttons Area */
.action-buttons {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
  padding: 8px 4px;
}

/* Drag Handle */
.drag-handle {
  cursor: grab;
  transition: all 0.2s ease;
  user-select: none;
  padding: 4px;
  border-radius: 4px;
}

.drag-handle:hover {
  cursor: grab;
  background-color: rgba(0, 0, 0, 0.05);
}

.drag-handle:active {
  cursor: grabbing;
}

.drag-icon {
  width: 16px;
  height: 16px;
  color: #6c757d;
  transition: color 0.2s ease;
}

.drag-handle:hover .drag-icon {
  color: #495057;
}

/* Delete Button Styles */
.delete-button {
  cursor: pointer;
  transition: all 0.2s ease;
  user-select: none;
  padding: 4px;
  border-radius: 4px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.delete-button:hover {
  background-color: rgba(220, 38, 38, 0.1);
}

.delete-button:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}

.delete-icon {
  width: 16px;
  height: 16px;
  color: #6b7280;
  transition: color 0.2s ease;
}

.delete-button:hover .delete-icon {
  color: #dc2626;
}

/* Add Button Styles */
.add-button-top,
.add-button-bottom {
  position: absolute;
  left: 50%;
  transform: translateX(-50%);
  width: 20px;
  height: 20px;
  background: #f59fc2;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  opacity: 0;
  transition: all 0.2s ease;
  z-index: 10;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1);
}

.add-button-top {
  top: -10px;
}

.add-button-bottom {
  bottom: -10px;
}

.add-button-top.visible,
.add-button-bottom.visible {
  opacity: 1;
}

.add-button-top:hover,
.add-button-bottom:hover {
  background: #f472b6;
  transform: translateX(-50%) scale(1.1);
}

.add-icon {
  width: 12px;
  height: 12px;
  color: white;
}

/* Column Drag Styles */
.header-cell[draggable="true"] {
  cursor: move;
  transition: all 0.2s ease;
  user-select: none;
}

.header-cell.column-dragging {
  opacity: 0.5;
  background: #e3f2fd !important;
  transform: rotate(1deg);
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.15);
  z-index: 1000;
}

.header-cell.column-drag-over {
  border-left: 2px solid #007bff;
  background: #f0f8ff !important;
}

/* Lens Number Column Styles */
.lens-no-cell {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  transition: all 0.2s ease;
  min-height: 80px;
}

.lens-no-content {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  z-index: 2;
}

.lens-no-text {
  display: block;
  transition: opacity 0.2s ease;
  z-index: 2;
}

/* Image Cell */
.image-cell {
  padding: 8px;
}

.image-preview {
  width: 100%;
  height: 60px;
  border-radius: 6px;
  overflow: hidden;
  border: 1px solid #e9ecef;
}

.image-preview img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.image-placeholder {
  width: 100%;
  height: 60px;
  border: 2px dashed #dee2e6;
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: all 0.2s;
  background: #f8f9fa;
}

.image-placeholder:hover {
  border-color: #f59fc2;
  background: #fef7f0;
}

.plus-icon {
  width: 24px;
  height: 24px;
  color: #6c757d;
}

.image-placeholder:hover .plus-icon {
  color: #f59fc2;
}

/* Number Input Special Styles */
.number-input :deep(.el-input__inner) {
  text-align: center;
  font-size: 12px;
  color: #6c757d;
  padding: 8px 4px;
  border-radius: 4px;
  transition: all 0.2s ease;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
}

.number-input :deep(.el-input__inner):focus {
  background-color: rgba(0, 0, 0, 0.05);
  color: #495057;
}

.number-input :deep(.el-input__inner)::placeholder {
  font-size: 11px;
  color: #adb5bd;
  text-align: center;
}

/* Scrollbar Styles */
.fixed-body::-webkit-scrollbar,
.scrollable-columns::-webkit-scrollbar {
  width: 8px;
  height: 8px;
}

.fixed-body::-webkit-scrollbar-track,
.scrollable-columns::-webkit-scrollbar-track {
  background: #f1f1f1;
  border-radius: 4px;
}

.fixed-body::-webkit-scrollbar-thumb,
.scrollable-columns::-webkit-scrollbar-thumb {
  background: #c1c1c1;
  border-radius: 4px;
}

.fixed-body::-webkit-scrollbar-thumb:hover,
.scrollable-columns::-webkit-scrollbar-thumb:hover {
  background: #a8a8a8;
}

/* Responsive Design */
@media (max-width: 1200px) {
  .shot-table-container {
    max-height: 80vh;
  }

  .fixed-header {
    grid-template-columns: 50px 60px;
  }

  .fixed-row {
    grid-template-columns: 50px 60px;
  }

  .header-cell,
  .cell {
    padding: 8px 6px;
    font-size: 12px;
  }
}

@media (max-width: 768px) {
  .shot-table-container {
    margin: 10px;
    max-height: 50vh;
  }

  .fixed-header {
    grid-template-columns: 40px 50px;
  }

  .fixed-row {
    grid-template-columns: 40px 50px;
  }

  .header-cell,
  .cell {
    padding: 6px 4px;
    font-size: 11px;
  }

  .image-placeholder,
  .image-preview {
    height: 50px;
  }
}

/* Template Dropdown List Styles */
.template-dropdown-container {
  position: relative;
}

.dropdown-arrow {
  width: 16px;
  height: 16px;
  margin-left: 8px;
  transition: transform 0.2s ease;
}

.dropdown-arrow.rotated {
  transform: rotate(180deg);
}

.template-dropdown {
  position: absolute;
  top: 100%;
  left: 0;
  right: 0;
  background: white;
  border: 1px solid #e0e0e0;
  border-radius: 8px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
  z-index: 1000;
  margin-top: 4px;
  min-width: 200px;
}

.dropdown-header {
  padding: 12px 16px;
  border-bottom: 1px solid #e0e0e0;
  background: #f8f9fa;
  border-radius: 8px 8px 0 0;
  font-weight: 600;
  color: #495057;
}

.dropdown-list {
  max-height: 200px;
  overflow-y: auto;
}

.dropdown-item {
  padding: 12px 16px;
  cursor: pointer;
  transition: background-color 0.2s ease;
  border-bottom: 1px solid #f0f0f0;
}

.dropdown-item:last-child {
  border-bottom: none;
}

.dropdown-item:hover {
  background-color: #f5f7fa;
}

.dropdown-item.active {
  background-color: #e6f7ff;
  color: #1890ff;
}

.template-info {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.template-name {
  font-weight: 500;
}

.default-badge {
  font-size: 10px;
  color: #f59e0b;
  background: #fef3c7;
  padding: 2px 6px;
  border-radius: 4px;
  font-weight: 600;
}

/* Modal Styles */
.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 2000;
}

.modal-content {
  background: white;
  border-radius: 12px;
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.2);
  width: 90%;
  max-width: 400px;
  max-height: 90vh;
  overflow: hidden;
}

.modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 20px 24px;
  border-bottom: 1px solid #e0e0e0;
}

.modal-header h3 {
  margin: 0;
  font-size: 18px;
  font-weight: 600;
  color: #333;
}

.close-button {
  background: none;
  border: none;
  cursor: pointer;
  padding: 4px;
  border-radius: 4px;
  transition: background-color 0.2s ease;
}

.close-button:hover {
  background-color: #f5f5f5;
}

.close-button svg {
  width: 20px;
  height: 20px;
  color: #666;
}

.modal-body {
  padding: 24px;
}

.modal-description {
  margin: 0 0 16px 0;
  color: #666;
  font-size: 14px;
}

.template-name-input {
  width: 100%;
}

.modal-footer {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  padding: 20px 24px;
  border-top: 1px solid #e0e0e0;
  background: #f8f9fa;
}

.cancel-button {
  background-color: #6c757d !important;
  border-color: #6c757d !important;
  color: white !important;
  border-radius: 8px !important;
}

.cancel-button:hover {
  background-color: #5a6268 !important;
  border-color: #5a6268 !important;
}

.create-button {
  background-color: #f59fc2 !important;
  border-color: #f59fc2 !important;
  color: white !important;
  border-radius: 8px !important;
}

.create-button:hover {
  background-color: #f472b6 !important;
  border-color: #f472b6 !important;
}

/* Column Management Styles */
.header-cell {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
}

.column-title-container {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  flex: 1;
  min-width: 0;
}

.column-title {
  cursor: pointer;
  padding: 4px 8px;
  border-radius: 4px;
  transition: background-color 0.2s ease;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 100%;
}

.column-title:hover {
  background-color: rgba(0, 0, 0, 0.05);
}

.column-name-input {
  width: 100%;
  min-width: 60px;
}

.column-name-input .el-input__inner {
  text-align: center;
  font-weight: 600;
  border: 2px solid #f59fc2;
}

.add-column-button {
  position: absolute;
  top: 50%;
  transform: translateY(-50%);
  width: 16px;
  height: 16px;
  background: #f59fc2;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  z-index: 20;
  opacity: 0.8;
  transition: all 0.2s ease;
}

.add-column-button:hover {
  background: #f472b6;
  transform: translateY(-50%) scale(1.2);
  opacity: 1;
}

.add-column-left {
  left: -8px;
}

.add-column-right {
  right: -8px;
}

.delete-column-button {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  width: 18px;
  height: 18px;
  background: rgba(220, 38, 38, 0.9);
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  z-index: 25;
  opacity: 0.9;
  transition: all 0.2s ease;
}

.delete-column-button:hover {
  background: #dc2626;
  transform: translate(-50%, -50%) scale(1.1);
  opacity: 1;
}

.delete-column-button .delete-icon {
  width: 10px;
  height: 10px;
  color: white;
}
</style>
