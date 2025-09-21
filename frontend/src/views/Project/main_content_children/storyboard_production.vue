<script setup lang="ts">
import { ref, onMounted, computed, onUnmounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getPlanLenses, getProjectPlans, type LensDTO, type ShootingPlanDTO, createLens, patchLens, deleteLens, batchUpdateLensOrder, type LensOrderUpdate } from '@/api/plans'
import { getTemplates, type TemplateDTO } from '@/api/templates'
import { ElMessage } from 'element-plus'
import { ArrowDown } from '@element-plus/icons-vue'
import { usePlanSelection } from '@/composables/usePlanSelection'
import { useProjectsStore } from '@/stores/projects'
import { useUserStore } from '@/stores/user'
import { usePlansStore } from '@/stores/plans'
import { uploadLensImage } from '@/utils/media'
import { reorderLenses, recalculateLensNumbers, generateNewLensNo, type LensItem } from '@/utils/lensSorting'

// 镜头表数据结构
interface ShotItem {
  id: number
  order_index: number
  lens_no: string
  name?: string
  description?: string
  storyboard_image?: string
  reference_image?: string
  scenery?: 'ECU' | 'CU' | 'MCU' | 'MCS' | 'MS' | 'MFS' | 'MLS' | 'LS' | 'ELS'
  duration_seconds?: number
  content?: string
  remark?: string
  scenario_expectations?: string
  sound?: string
  camera_angle?: 'EYE' | 'HIGH' | 'LOW' | 'DUTCH' | 'OTS' | 'BIRD'
  movement_mirror?: 'STATIC' | 'PAN' | 'TILT' | 'TRUCK' | 'PEDESTAL' | 'DOLLY' | 'ZOOM' | 'FOLLOW' | 'PULL_BACK' | 'ARC' | 'TRACKING'
  camera_support?: 'TRIPOD' | 'DOLLY' | 'HANDHELD' | 'GIMBAL' | 'DRONE' | 'CRANE'
  focal_length?: number
  is_deleted?: boolean
  is_initial?: boolean // Whether it's an initial lens
  // 支持动态字段
  [key: string]: any
}

// 路由信息
const route = useRoute()
const router = useRouter()

// 使用stores和composables
const projectsStore = useProjectsStore()
const userStore = useUserStore()
const plansStore = usePlansStore()

// 项目相关
const selectedProject = ref<any>(null)
const storyboardProjects = computed(() => {
  return projectsStore.projects.filter(project => project.type === 'Storyboard')
})

// 拍摄计划列表
const availablePlans = ref<ShootingPlanDTO[]>([])
const plansLoading = ref(false)

// 模板相关
const currentTemplate = ref<TemplateDTO | null>(null)
const templateLoading = ref(false)

// 镜头表数据
const combinedShotList = ref<ShotItem[]>([])
const loading = ref(false)
const saving = ref(false)
const hasUnsavedChanges = ref(false)

// 计算属性：获取当前plan ID
const currentPlanId = computed(() => {
  console.log('currentPlanId computed - selectedProject:', selectedProject.value?.title)
  console.log('currentPlanId computed - selectedPlan:', plansStore.selectedPlan?.title)
  console.log('currentPlanId computed - route.query.planId:', route.query.planId)
  console.log('currentPlanId computed - availablePlans.length:', availablePlans.value.length)

  // 如果没有选中的项目，返回null
  if (!selectedProject.value) {
    console.log('currentPlanId computed - no selected project, returning null')
    return null
  }

  // Priority from selected plan
  if (plansStore.selectedPlan?.id) {
    console.log('currentPlanId computed - using selectedPlan.id:', plansStore.selectedPlan.id)
    return plansStore.selectedPlan.id
  }

  // Then from query parameters, but only if the project has plans
  const planIdFromQuery = route.query.planId
  if (planIdFromQuery && availablePlans.value.length > 0) {
    // 验证planId是否属于当前项目的拍摄计划
    const planExists = availablePlans.value.some(plan => plan.id === parseInt(planIdFromQuery as string))
    console.log('currentPlanId computed - checking planId:', planIdFromQuery, 'availablePlans:', availablePlans.value.map(p => p.id))
    if (planExists) {
      console.log('currentPlanId computed - using route.query.planId:', planIdFromQuery)
      return parseInt(planIdFromQuery as string)
    } else {
      console.log('currentPlanId computed - route.query.planId does not belong to current project, ignoring')
    }
  }

  // If no planId, show prompt message
  console.log('currentPlanId computed - no planId found, returning null')
  return null
})

// 监听 currentPlanId 变化，自动加载镜头数据
watch(currentPlanId, (newPlanId, oldPlanId) => {
  console.log('Production: currentPlanId changed from', oldPlanId, 'to', newPlanId)
  if (newPlanId && newPlanId !== oldPlanId) {
    fetchLensData(false) // 不显示消息，因为这是自动切换
  }
}, { immediate: false })

// 计算属性：按钮是否应该禁用
const isNewShotDisabled = computed(() => !currentPlanId.value)
const isExportDisabled = computed(() => !currentPlanId.value)

// 获取项目下的拍摄计划列表
const fetchPlans = async (projectId: number) => {
  plansLoading.value = true
  try {
    const response = await getProjectPlans(projectId)
    if (response.code === 200 && response.data) {
      availablePlans.value = response.data
    } else {
      ElMessage.error('Failed to fetch shooting plans')
    }
  } catch (error) {
    console.error('Failed to fetch shooting plans:', error)
      ElMessage.error('Failed to fetch shooting plans')
  } finally {
    plansLoading.value = false
  }
}

// 获取指定项目的拍摄计划（用于项目切换）
const fetchPlansForProject = async (projectId: number) => {
  plansLoading.value = true
  try {
    const response = await getProjectPlans(projectId)
    if (response.code === 200 && response.data) {
      availablePlans.value = response.data
      console.log(`Fetched ${response.data.length} plans for project ${projectId}`)
    } else {
      console.warn('No shooting plans found for project:', projectId)
      availablePlans.value = []
    }
  } catch (error) {
    console.error('Failed to fetch shooting plans for project:', projectId, error)
    availablePlans.value = []
  } finally {
    plansLoading.value = false
  }
}

// 智能选择plan的策略 - 简化版本
const selectBestPlan = (availablePlans: ShootingPlanDTO[]) => {
  if (availablePlans.length === 0) return null

  console.log('Available plans for smart selection:', availablePlans.map(p => ({ id: p.id, title: p.scenes_title, lenses: p.lenses_count })))

  // 1. 优先使用路由中的planId
  const planIdFromRoute = route.query.planId
  if (planIdFromRoute) {
    const planFromRoute = availablePlans.find(plan => plan.id === parseInt(planIdFromRoute as string))
    if (planFromRoute) {
      console.log('✅ Using plan from route:', planFromRoute.scenes_title)
      return planFromRoute
    }
  }

  // 2. 尝试恢复最近使用的plan
  try {
    const recentPlanId = sessionStorage.getItem('recent_plan_for_project_' + selectedProject.value?.id)
    if (recentPlanId) {
      const recentPlan = availablePlans.find(plan => plan.id === parseInt(recentPlanId))
      if (recentPlan) {
        console.log('✅ Using recent plan:', recentPlan.scenes_title)
        return recentPlan
      }
    }
  } catch (error) {
    console.error('Failed to parse recent plan:', error)
  }

  // 3. 选择有镜头数据的plan（更可能有内容）
  const planWithLenses = availablePlans.find(plan => plan.lenses_count > 0)
  if (planWithLenses) {
    console.log('✅ Using plan with lenses:', planWithLenses.scenes_title)
    return planWithLenses
  }

  // 4. 选择第一个plan（简单可靠）
  console.log('✅ Using first available plan:', availablePlans[0].scenes_title)
  return availablePlans[0]
}

// 保存最近使用的plan到sessionStorage - 简化版本
const saveRecentPlan = (plan: ShootingPlanDTO) => {
  try {
    const key = 'recent_plan_for_project_' + selectedProject.value?.id
    sessionStorage.setItem(key, plan.id.toString())
    console.log('💾 Saved recent plan:', plan.scenes_title, 'for project:', selectedProject.value?.title)
  } catch (error) {
    console.error('Failed to save recent plan:', error)
  }
}

// 获取所有项目的拍摄计划（用于下拉菜单）
const getAllPlans = async () => {
  plansLoading.value = true
  try {
    const userId = userStore.getCurrentUserId()
    if (!userId) return

    // Get all Storyboard projects for the user
    await projectsStore.fetchByUser(userId)
    const projects = storyboardProjects.value

    // Get shooting plans for all projects
    const allPlans: ShootingPlanDTO[] = []
    for (const project of projects) {
      try {
        const response = await getProjectPlans(Number(project.id))
        if (response.code === 200 && response.data) {
          allPlans.push(...response.data)
        }
      } catch (error) {
        console.error(`Failed to fetch shooting plans for project ${project.id}:`, error)
      }
    }

    availablePlans.value = allPlans
  } catch (error) {
    console.error('Failed to fetch shooting plans:', error)
      ElMessage.error('Failed to fetch shooting plans')
  } finally {
    plansLoading.value = false
  }
}

// 判断是否为初始镜头的函数 - 只有第一个shot显示Initial标识
const isInitialLens = (lens: LensDTO, allLenses: LensDTO[]): boolean => {
  // 只有第一个shot（order_index最小的）才显示Initial标识
  const sortedLenses = allLenses.sort((a, b) => a.order_index - b.order_index)
  return lens.id === sortedLenses[0]?.id
}

// 将API数据转换为ShotItem格式
const convertLensToShotItem = (lens: LensDTO, allLenses: LensDTO[]): ShotItem => {
  return {
    id: lens.id,
    order_index: lens.order_index,
    lens_no: lens.lens_no,
    name: lens.name || '',
    description: lens.description || '',
    storyboard_image: lens.storyboard_image || '',
    reference_image: lens.reference_image || '',
    scenery: lens.scenery as any,
    duration_seconds: lens.duration_seconds || 0,
    content: lens.content || '',
    remark: lens.remark || '',
    scenario_expectations: lens.scenario_expectations || '',
    sound: lens.sound || '',
    camera_angle: lens.camera_angle as any,
    movement_mirror: lens.movement_mirror as any,
    camera_support: lens.camera_support as any,
    focal_length: lens.focal_length || undefined,
    is_deleted: false,
    is_initial: isInitialLens(lens, allLenses)
  }
}

// 选择拍摄计划
const selectPlan = (plan: ShootingPlanDTO) => {
  const planData = {
    id: plan.id,
    title: plan.scenes_title,
    count: plan.lenses_count,
    date: plan.shooting_date || '',
    time: plan.shooting_time || '',
    timePeriod: plan.time_period,
    inOrOut: plan.interior_or_exterior as 'Indoor' | 'Outdoors',
    location: plan.shooting_location || '',
    lenses: []
  }

  plansStore.saveSelectedPlan(planData)

  // 更新路由参数，保持 planId
  const query: any = { tab: 'board' }
  if (route.query.planId !== plan.id.toString()) {
    query.planId = plan.id.toString()
  }

  router.push({ path: '/project', query })

  // 保存最近使用的plan
  saveRecentPlan(plan)

  // Refetch lens data
  fetchLenses()
}

// 获取镜头数据
// 获取镜头数据
const fetchLenses = async () => {
  if (!currentPlanId.value) return

  loading.value = true
  try {
    const response = await getPlanLenses(currentPlanId.value)
    if (response.code === 200 && response.data) {
      combinedShotList.value = response.data.map(lens => convertLensToShotItem(lens, response.data))
    } else {
      ElMessage.error('Failed to fetch shot data')
    }
  } catch (error) {
    console.error('获取镜头数据失败:', error)
    ElMessage.error('Failed to get lens data')
  } finally {
    loading.value = false
  }
}

const fetchLensData = async (showMessage = true) => {
  if (!currentPlanId.value) {
    if (showMessage) {
      ElMessage.warning('Please select a shooting plan first')
    }
    return
  }

  loading.value = true
  try {
    const response = await getPlanLenses(currentPlanId.value)
    if (response.code === 200 && response.data) {
      combinedShotList.value = response.data.map(lens => convertLensToShotItem(lens, response.data))
      if (showMessage) {
        ElMessage.success(`Successfully loaded ${combinedShotList.value.length} ${combinedShotList.value.length === 1 ? 'shot' : 'shots'}`)
      }
    } else {
      if (showMessage) {
        ElMessage.error('Failed to fetch shot data')
      }
    }
  } catch (error) {
    console.error('获取镜头数据失败:', error)
    if (showMessage) {
      ElMessage.error('Failed to get lens data')
    }
  } finally {
    loading.value = false
  }
}

// 保存镜头数据到服务器
const saveLensToServer = async (lens: ShotItem) => {
  if (!currentPlanId.value) return

  try {
    // 基础字段
    const lensData: any = {
      shooting_plan_id: currentPlanId.value,
      lens_no: lens.lens_no,
      name: lens.name || '',
      description: lens.description || '',
      storyboard_image: lens.storyboard_image || '',
      reference_image: lens.reference_image || '',
      scenery: lens.scenery,
      duration_seconds: lens.duration_seconds || 0,
      content: lens.content || '',
      remark: lens.remark || '',
      scenario_expectations: lens.scenario_expectations || '',
      sound: lens.sound || '',
      camera_angle: lens.camera_angle,
      movement_mirror: lens.movement_mirror,
      camera_support: lens.camera_support,
      focal_length: lens.focal_length
    }

    // 添加动态字段（从模板配置中获取）
    if (currentTemplate.value?.column_config) {
      try {
        const config = typeof currentTemplate.value.column_config === 'string'
          ? JSON.parse(currentTemplate.value.column_config)
          : currentTemplate.value.column_config

        config.forEach((col: any) => {
          // 只添加不在基础字段中的自定义字段
          if (!lensData.hasOwnProperty(col.key) && col.key !== 'storyboard' && col.key !== 'reference') {
            lensData[col.key] = lens[col.key] || ''
          }
        })
      } catch (error) {
        console.error('Failed to parse template config for dynamic fields:', error)
      }
    }

    if (lens.id > 0) {
      // 更新现有镜头（正数ID表示已存在于数据库）
      await patchLens(lens.id, lensData)
    } else {
      // 创建新镜头（负数ID或0表示新创建的）
      const response = await createLens(lensData)
      if (response.code === 201) {
        // 更新本地数据中的ID，将负数ID替换为服务器返回的正数ID
        const oldId = lens.id
        lens.id = response.data.id
        console.log('新镜头保存成功，ID从', oldId, '更新为:', lens.id)

        // 更新combinedShotList中的对应项
        const itemIndex = combinedShotList.value.findIndex(item => item.id === oldId)
        if (itemIndex !== -1) {
          combinedShotList.value[itemIndex].id = response.data.id
        }
      }
    }
  } catch (error) {
    console.error('保存镜头失败:', error)
    ElMessage.error('Failed to save lens')
  }
}

// 批量保存所有镜头
const saveAllLenses = async () => {
  if (!currentPlanId.value || saving.value) return

  saving.value = true
  try {
    const activeLenses = combinedShotList.value.filter(item => !item.is_deleted)

    for (const lens of activeLenses) {
      await saveLensToServer(lens)
    }

    hasUnsavedChanges.value = false
    ElMessage.success('Lens data saved successfully')
  } catch (error) {
    console.error('批量保存失败:', error)
    ElMessage.error('Save failed')
  } finally {
    saving.value = false
  }
}

// 自动保存（防抖）
let saveTimeout: number | null = null
const autoSave = () => {
  hasUnsavedChanges.value = true

  if (saveTimeout) {
    clearTimeout(saveTimeout)
  }

  saveTimeout = setTimeout(() => {
    saveAllLenses()
  }, 2000) // 2秒后自动保存
}

// 监听所有输入字段的变化
const handleFieldChange = () => {
  autoSave()
}

// 添加新行
const addNewRow = async () => {
  if (!currentPlanId.value) {
    ElMessage.warning('Please select a shooting plan first')
    return
  }

  try {
    // 生成新的镜号
    const newLensNo = generateNewLensNo(combinedShotList.value)
    
    // 创建新镜头
    const newShot: ShotItem = {
      id: -Date.now(), // 使用负数ID表示新创建的镜头
      order_index: combinedShotList.value.length + 1,
      lens_no: newLensNo,
      name: '',
      description: '',
      storyboard_image: '',
      reference_image: '',
      scenery: undefined,
      duration_seconds: 0,
      content: '',
      remark: '',
      scenario_expectations: '',
      sound: '',
      camera_angle: undefined,
      movement_mirror: undefined,
      camera_support: undefined,
      focal_length: undefined,
      is_deleted: false,
      is_initial: false
    }

    // 根据模板的默认值初始化新行
    if (currentTemplate.value?.default_values) {
      try {
        const defaultValues = typeof currentTemplate.value.default_values === 'string'
          ? JSON.parse(currentTemplate.value.default_values)
          : currentTemplate.value.default_values

        Object.keys(defaultValues).forEach(key => {
          if (defaultValues[key] !== undefined && defaultValues[key] !== null) {
            newShot[key] = defaultValues[key]
          }
        })
      } catch (error) {
        console.error('Failed to parse template default values:', error)
      }
    }

    // 添加到列表
    combinedShotList.value.push(newShot)

    // 重新计算排序和镜号
    combinedShotList.value = recalculateLensNumbers(combinedShotList.value)

    // 自动保存
    autoSave()
  } catch (error) {
    console.error('添加新行失败:', error)
    ElMessage.error('Failed to add new row')
  }
}

// 导出功能 - 跳转到Export页面
const exportData = () => {
  if (!currentPlanId.value) {
    ElMessage.warning('Please select a shooting plan first')
    return
  }

  // 跳转到Export页面，传递分镜表格相关参数
  router.push({
    path: '/export',
    query: {
      type: 'storyboard_production',
      planId: currentPlanId.value.toString(),
      projectId: selectedProject.value?.id?.toString(),
      planName: plansStore.selectedPlanName
    }
  })
}

// 删除行（软删除）
const deleteRow = async (itemId: number) => {
  // 检查是否至少有一行
  const activeRows = combinedShotList.value.filter(item => !item.is_deleted)
  if (activeRows.length <= 1) {
    ElMessage.warning('You need at least one row!')
    return
  }

  try {
    // 软删除：标记为已删除
    const item = combinedShotList.value.find(item => item.id === itemId)
    if (item) {
      item.is_deleted = true
      console.log('行已软删除:', itemId)

      // 如果镜头已保存到服务器，则删除服务器数据
      if (item.id > 0) {
        try {
          await deleteLens(item.id)
        } catch (error) {
          console.error('删除服务器镜头失败:', error)
          ElMessage.error('Failed to delete lens')
        }
      }

      // 重新计算剩余镜头的排序和镜号
      combinedShotList.value = recalculateLensNumbers(combinedShotList.value.filter(item => !item.is_deleted))

      // 自动保存
      autoSave()
    }
  } catch (error) {
    console.error('删除行失败:', error)
    ElMessage.error('Failed to delete row')
  }
}

// 处理图片上传
const handleImageUpload = async (event: Event, itemId: number, field: 'storyboard_image' | 'reference_image') => {
  const target = event.target as HTMLInputElement
  const file = target.files?.[0]
  if (file) {
    try {
      // 显示上传进度
      ElMessage.info('Uploading image...')

      // 使用后端上传API
      const result = await uploadLensImage(file, {
        user_id: userStore.getCurrentUserId() || undefined,
        project_id: selectedProject.value?.id || undefined,
        plan_id: currentPlanId.value || undefined,
        lens_id: itemId,
        update_field: field
      })

      const item = combinedShotList.value.find(item => item.id === itemId)
      if (item && result) {
        item[field] = result.url  // 存储文件URL而不是Base64
        ElMessage.success('Image uploaded successfully!')
        // 自动保存
        autoSave()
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

// 拖拽功能
const draggedItem = ref<ShotItem | null>(null)
const draggedIndex = ref<number>(-1)

// 开始拖拽
const handleDragStart = (event: DragEvent, item: ShotItem, index: number) => {
  draggedItem.value = item
  draggedIndex.value = index
  if (event.dataTransfer) {
    event.dataTransfer.effectAllowed = 'move'
    event.dataTransfer.setData('text/html', '')
  }

  // 添加拖拽样式
  const target = event.target as HTMLElement
  const row = target.closest('.fixed-row')
  if (row) {
    row.classList.add('dragging')
  }
}

// 拖拽结束
const handleDragEnd = () => {
  // 移除拖拽样式
  const draggingElements = document.querySelectorAll('.dragging')
  draggingElements.forEach(el => el.classList.remove('dragging'))

  draggedItem.value = null
  draggedIndex.value = -1
}

// 拖拽悬停
const handleDragOver = (event: DragEvent) => {
  event.preventDefault()
  if (event.dataTransfer) {
    event.dataTransfer.dropEffect = 'move'
  }

  // 添加悬停样式
  const target = event.target as HTMLElement
  const row = target.closest('.fixed-row')
  if (row && !row.classList.contains('dragging')) {
    row.classList.add('drag-over')
  }
}

// 拖拽离开
const handleDragLeave = (event: DragEvent) => {
  const target = event.target as HTMLElement
  const row = target.closest('.fixed-row')
  if (row) {
    row.classList.remove('drag-over')
  }
}

// 放置
const handleDrop = async (event: DragEvent, targetIndex: number) => {
  event.preventDefault()

  // 移除悬停样式
  const target = event.target as HTMLElement
  const row = target.closest('.fixed-row')
  if (row) {
    row.classList.remove('drag-over')
  }

  if (draggedIndex.value === -1 || draggedIndex.value === targetIndex) {
    return
  }

  try {
    // 使用新的排序算法重新排列镜头
    const reorderedLenses = reorderLenses(combinedShotList.value, draggedIndex.value, targetIndex)
    
    // 更新本地数据
    combinedShotList.value = reorderedLenses

    // 批量更新服务器数据
    await batchUpdateLensOrderToServer()

    console.log('拖拽完成，新顺序:', combinedShotList.value.map(item => item.lens_no))
  } catch (error) {
    console.error('拖拽排序失败:', error)
    ElMessage.error('Failed to reorder lenses')
  }
}

// 更新排序号
const updateSortNumbers = () => {
  const activeRows = combinedShotList.value.filter(item => !item.is_deleted)
  activeRows.forEach((item, index) => {
    item.order_index = index + 1
    item.lens_no = (index + 1).toString()
  })

  // 自动保存
  autoSave()
}

// 批量更新服务器数据
const batchUpdateLensOrderToServer = async () => {
  if (!currentPlanId.value) return

  try {
    // 只更新已存在的镜头（ID > 0），过滤掉新创建的镜头（ID < 0）
    const lensUpdates: LensOrderUpdate[] = combinedShotList.value
      .filter(lens => lens.id > 0)
      .map(lens => ({
        lens_id: lens.id,
        order_index: lens.order_index,
        lens_no: lens.lens_no
      }))

    if (lensUpdates.length > 0) {
      await batchUpdateLensOrder({
        plan_id: currentPlanId.value,
        lens_updates: lensUpdates
      })
      console.log('批量更新排序成功，更新了', lensUpdates.length, '个镜头')
    } else {
      console.log('没有需要更新的镜头排序')
    }
  } catch (error) {
    console.error('批量更新排序失败:', error)
    ElMessage.error('Failed to update lens order')
  }
}

// 列配置管理 - 从模板动态加载
const columnConfig = computed(() => {
  if (currentTemplate.value?.column_config) {
    try {
      const config = typeof currentTemplate.value.column_config === 'string'
        ? JSON.parse(currentTemplate.value.column_config)
        : currentTemplate.value.column_config
      return config.map((col: any) => ({
        key: col.key,
        label: col.label,
        width: col.width || 120,
        visible: col.visible !== false
      }))
    } catch (error) {
      console.error('Failed to parse template column config:', error)
    }
  }

  // 默认列配置（如果模板加载失败）
  return [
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
})

// 列宽管理 - 从模板动态计算
const columnWidths = computed(() => {
  const widths: Record<string, number> = {}
  columnConfig.value.forEach((col: any) => {
    widths[col.key] = col.width
  })
  return widths
})

// 列拖拽相关变量
const draggedColumn = ref<string | null>(null)
const draggedColumnIndex = ref<number>(-1)

// 悬停行ID
const hoveredRowId = ref<number | null>(null)

// 拖拽调整列宽
let isResizing = false
let currentColumn = ''
let startX = 0
let startWidth = 0

const startResize = (event: MouseEvent, column: string) => {
  isResizing = true
  currentColumn = column
  startX = event.clientX
  startWidth = columnWidths.value[column as keyof typeof columnWidths.value]

  document.addEventListener('mousemove', handleResize)
  document.addEventListener('mouseup', stopResize)
  event.preventDefault()
}

const handleResize = (event: MouseEvent) => {
  if (!isResizing) return

  const deltaX = event.clientX - startX
  const newWidth = Math.max(80, startWidth + deltaX) // 最小宽度80px

  columnWidths.value[currentColumn as keyof typeof columnWidths.value] = newWidth
}

const stopResize = () => {
  isResizing = false
  currentColumn = ''
  document.removeEventListener('mousemove', handleResize)
  document.removeEventListener('mouseup', stopResize)
}

// 列拖拽处理函数
const handleColumnDragStart = (event: DragEvent, columnKey: string, index: number) => {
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

const handleColumnDrop = (event: DragEvent, targetIndex: number) => {
  event.preventDefault()

  // 移除悬停样式
  const target = event.target as HTMLElement
  const headerCell = target.closest('.header-cell')
  if (headerCell) {
    headerCell.classList.remove('column-drag-over')
  }

  if (draggedColumnIndex.value === -1 || draggedColumnIndex.value === targetIndex) {
    return
  }

  // 重新排列列配置
  const newColumnConfig = [...columnConfig.value]
  const dragged = newColumnConfig[draggedColumnIndex.value]
  newColumnConfig.splice(draggedColumnIndex.value, 1)
  newColumnConfig.splice(targetIndex, 0, dragged)

  // 更新列配置
  // 列配置现在从模板动态计算，不需要手动更新

  // 保存到本地存储
  saveColumnOrder()

  console.log('Column drag and drop complete, new order:', columnConfig.value.map((col: any) => col.label))
}

// 保存列顺序到本地存储
const saveColumnOrder = () => {
  const columnOrder = columnConfig.value.map((col: any) => col.key)
  localStorage.setItem('storyboard-column-order', JSON.stringify(columnOrder))
}

// 从本地存储加载列顺序
const loadColumnOrder = () => {
  const savedOrder = localStorage.getItem('storyboard-column-order')
  if (savedOrder) {
    try {
      const order = JSON.parse(savedOrder)
      const originalConfig = [
        { key: 'storyboard', label: 'Storyboard', width: 120 },
        { key: 'reference', label: 'Reference', width: 120 },
        { key: 'scenery', label: 'Scenery', width: 140 },
        { key: 'duration', label: 'Duration(s)', width: 100 },
        { key: 'content', label: 'Content', width: 150 },
        { key: 'remark', label: 'Remark', width: 150 },
        { key: 'scenario', label: 'Scenario', width: 150 },
        { key: 'sound', label: 'Sound', width: 120 },
        { key: 'cameraAngle', label: 'Camera Angle', width: 120 },
        { key: 'movement', label: 'Movement', width: 120 },
        { key: 'support', label: 'Support', width: 120 },
        { key: 'focalLength', label: 'Focal Length(mm)', width: 140 }
      ]

      // 检查是否包含scenery列，如果没有则清除本地存储
      if (!order.includes('scenery')) {
        console.log('Scenery column not found in saved order, clearing localStorage')
        localStorage.removeItem('storyboard-column-order')
        return
      }

      // 按照保存的顺序重新排列
      const reorderedConfig = order.map((key: string) =>
        originalConfig.find(col => col.key === key)
      ).filter(Boolean)

      // 列配置现在从模板动态计算，不需要手动更新
    } catch (error) {
      console.error('Failed to load column order:', error)
      // 如果解析失败，清除本地存储
      localStorage.removeItem('storyboard-column-order')
    }
  }
}

// 显示添加按钮
const showAddButtons = (itemId: number) => {
  hoveredRowId.value = itemId
}

// 隐藏添加按钮
const hideAddButtons = (itemId: number) => {
  hoveredRowId.value = null
}

// 在指定行上方添加新行
const addRowAbove = async (targetItemId: number) => {
  const targetIndex = combinedShotList.value.findIndex(item => item.id === targetItemId)
  if (targetIndex === -1) return

  try {
    const newItem: ShotItem = {
      id: -Date.now(), // 使用负数ID表示新创建的镜头
      order_index: 0, // 临时值，会被重新计算
      lens_no: '', // 临时值，会被重新计算
      name: '',
      description: '',
      storyboard_image: '',
      reference_image: '',
      scenery: undefined,
      duration_seconds: 0,
      content: '',
      remark: '',
      scenario_expectations: '',
      sound: '',
      camera_angle: undefined,
      movement_mirror: undefined,
      camera_support: undefined,
      focal_length: undefined,
      is_deleted: false,
      is_initial: false
    }

    // 根据模板的默认值初始化新行
    if (currentTemplate.value?.default_values) {
      try {
        const defaultValues = typeof currentTemplate.value.default_values === 'string'
          ? JSON.parse(currentTemplate.value.default_values)
          : currentTemplate.value.default_values

        Object.keys(defaultValues).forEach(key => {
          if (defaultValues[key] !== undefined && defaultValues[key] !== null) {
            newItem[key] = defaultValues[key]
          }
        })
      } catch (error) {
        console.error('Failed to parse template default values:', error)
      }
    }

    // 插入到目标位置
    combinedShotList.value.splice(targetIndex, 0, newItem)

    // 重新计算排序和镜号
    combinedShotList.value = recalculateLensNumbers(combinedShotList.value)

    // 立即保存新添加的镜头到服务器
    await saveLensToServer(newItem)
    
    // 等待一小段时间确保服务器处理完成
    await new Promise(resolve => setTimeout(resolve, 100))
    
    // 批量更新所有镜头的排序到服务器
    await batchUpdateLensOrderToServer()
  } catch (error) {
    console.error('在上方添加行失败:', error)
    ElMessage.error('Failed to add row above')
  }
}

// 在指定行下方添加新行
const addRowBelow = async (targetItemId: number) => {
  const targetIndex = combinedShotList.value.findIndex(item => item.id === targetItemId)
  if (targetIndex === -1) return

  try {
    const newItem: ShotItem = {
      id: -Date.now(), // 使用负数ID表示新创建的镜头
      order_index: 0, // 临时值，会被重新计算
      lens_no: '', // 临时值，会被重新计算
      name: '',
      description: '',
      storyboard_image: '',
      reference_image: '',
      scenery: undefined,
      duration_seconds: 0,
      content: '',
      remark: '',
      scenario_expectations: '',
      sound: '',
      camera_angle: undefined,
      movement_mirror: undefined,
      camera_support: undefined,
      focal_length: undefined,
      is_deleted: false,
      is_initial: false
    }

    // 根据模板的默认值初始化新行
    if (currentTemplate.value?.default_values) {
      try {
        const defaultValues = typeof currentTemplate.value.default_values === 'string'
          ? JSON.parse(currentTemplate.value.default_values)
          : currentTemplate.value.default_values

        Object.keys(defaultValues).forEach(key => {
          if (defaultValues[key] !== undefined && defaultValues[key] !== null) {
            newItem[key] = defaultValues[key]
          }
        })
      } catch (error) {
        console.error('Failed to parse template default values:', error)
      }
    }

    // 插入到目标位置的下方
    combinedShotList.value.splice(targetIndex + 1, 0, newItem)

    // 重新计算排序和镜号
    combinedShotList.value = recalculateLensNumbers(combinedShotList.value)

    // 立即保存新添加的镜头到服务器
    await saveLensToServer(newItem)
    
    // 等待一小段时间确保服务器处理完成
    await new Promise(resolve => setTimeout(resolve, 100))
    
    // 批量更新所有镜头的排序到服务器
    await batchUpdateLensOrderToServer()
  } catch (error) {
    console.error('在下方添加行失败:', error)
    ElMessage.error('Failed to add row below')
  }
}

// 数字输入校验
const validateNumber = (value: string, item: ShotItem, field: 'duration_seconds' | 'focal_length') => {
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

  // 自动保存
  autoSave()
}

// 加载项目模板
const loadProjectTemplate = async (project: any) => {
  if (!project?.template) {
    console.log('Project has no template specified, using default')
    return
  }

  templateLoading.value = true
  try {
    console.log('Loading template for project:', project.title, 'template:', project.template)
    const response = await getTemplates('all')
    if (response.code === 200) {
      // 查找项目指定的模板
      const template = response.data.find((t: TemplateDTO) =>
        t.name === project.template || t.id.toString() === project.template
      )

      if (template) {
        currentTemplate.value = template
        console.log('Template loaded successfully:', template.name)
      } else {
        console.warn('Template not found:', project.template)
        currentTemplate.value = null
      }
    }
  } catch (error) {
    console.error('Failed to load template:', error)
    currentTemplate.value = null
  } finally {
    templateLoading.value = false
  }
}

// 恢复项目选择
const restoreProjectSelection = () => {
  try {
    const savedProject = sessionStorage.getItem('shooting_plan_selected_project')
    if (savedProject) {
      const project = JSON.parse(savedProject)
      // 验证项目是否仍然存在于当前项目列表中
      const existsInList = projectsStore.projects.some(p => p.id === project.id)
      if (existsInList) {
        selectedProject.value = project
        console.log('Storyboard Production: Project restored from sessionStorage:', project.title)
        // 加载项目模板
        loadProjectTemplate(project)
        return true
      } else {
        // 如果项目不存在，清除保存的选择
        sessionStorage.removeItem('shooting_plan_selected_project')
      }
    }
  } catch (error) {
    console.error('Failed to restore project selection:', error)
    sessionStorage.removeItem('shooting_plan_selected_project')
  }
  return false
}

// 处理plan更新事件
const handlePlanUpdated = (event: CustomEvent) => {
  const { planId, updatedPlan } = event.detail
  console.log('Storyboard Production: Plan updated event received!')
  console.log('Storyboard Production: Plan updated:', planId, updatedPlan)
  console.log('Storyboard Production: Current plansStore.selectedPlan before update:', plansStore.selectedPlan)

  // 使用plan store更新plan数据
  plansStore.updatePlan(planId, updatedPlan)

  console.log('Storyboard Production: Current plansStore.selectedPlan after update:', plansStore.selectedPlan)
  console.log('Storyboard Production: Current plansStore.selectedPlanName after update:', plansStore.selectedPlanName)

  // 更新availablePlans列表中的对应plan
  const planIndex = availablePlans.value.findIndex(plan => plan.id === planId)
  if (planIndex !== -1) {
    availablePlans.value[planIndex] = updatedPlan
    console.log('Storyboard Production: Updated plan in availablePlans list')
  }
}

// 处理项目选择事件
const handleProjectSelect = async (event: Event) => {
  const customEvent = event as CustomEvent
  const { project } = customEvent.detail
  console.log('Storyboard Production: Project selected:', project)
  console.log('Current selectedProject:', selectedProject.value)

  // 防止重复处理同一个项目
  if (selectedProject.value && selectedProject.value.id === project.id) {
    console.log('Same project already selected, ignoring event')
    return
  }

  // 当项目切换时，清空当前plan选择和相关数据
  if (selectedProject.value && selectedProject.value.id !== project.id) {
    console.log('Project changed, clearing plan selection and data')
    console.log('Before clear - selectedPlan:', plansStore.selectedPlan?.title)
    console.log('Before clear - route.query.planId:', route.query.planId)

    plansStore.clearSelectedPlan()
    combinedShotList.value = []
    availablePlans.value = []
    console.log('Data cleared successfully')
    console.log('After clear - selectedPlan:', plansStore.selectedPlan?.title)

    // 清空路由中的planId参数
    if (route.query.planId) {
      console.log('Clearing route.query.planId:', route.query.planId)
      router.replace({
        path: route.path,
        query: { ...route.query, planId: undefined }
      })
      // 等待路由更新完成
      await new Promise(resolve => setTimeout(resolve, 50))
    }

    // 重新获取新项目的拍摄计划
    if (project?.id) {
      await fetchPlansForProject(project.id)
      // 获取拍摄计划后，尝试自动选择第一个可用的plan
      if (availablePlans.value.length > 0) {
        const firstPlan = availablePlans.value[0]
        console.log('Auto-selecting first available plan:', firstPlan.scenes_title)
        selectPlan(firstPlan)
      } else {
        console.log('No plans available for project:', project.title)
        // 确保没有plan选择
        plansStore.clearSelectedPlan()
      }
    }
  } else if (!selectedProject.value) {
    console.log('No previous project, just setting new project')
    // 获取新项目的拍摄计划
    if (project?.id) {
      await fetchPlansForProject(project.id)
      // 获取拍摄计划后，尝试自动选择第一个可用的plan
      if (availablePlans.value.length > 0) {
        const firstPlan = availablePlans.value[0]
        console.log('Auto-selecting first available plan:', firstPlan.scenes_title)
        selectPlan(firstPlan)
      } else {
        console.log('No plans available for project:', project.title)
        // 确保没有plan选择
        plansStore.clearSelectedPlan()
      }
    }
  } else {
    console.log('Same project selected, no need to clear')
  }

  selectedProject.value = project

  // 加载项目模板
  await loadProjectTemplate(project)

  // 更新sessionStorage中的项目选择，防止其他页面恢复旧状态
  try {
    sessionStorage.setItem('shooting_plan_selected_project', JSON.stringify(project))
    sessionStorage.setItem('recent_project_selection', 'true')
    console.log('Updated sessionStorage with new project:', project.title)
  } catch (error) {
    console.error('Failed to update sessionStorage:', error)
  }

  // 通知侧边栏更新选中状态
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent('sidebar:project:selected', {
      detail: { project: project }
    }))
  }

  // 强制触发响应式更新
  console.log('Final state - selectedProject:', selectedProject.value?.title)
  console.log('Final state - selectedPlan:', plansStore.selectedPlan?.title)
  console.log('Final state - currentPlanId:', currentPlanId.value)
}

onMounted(async () => {
  console.log('Storyboard Production component mounted successfully!')

  // 监听项目选择事件
  if (typeof window !== 'undefined') {
    console.log('Storyboard Production: Setting up event listeners')
    window.addEventListener('project:data:selected', handleProjectSelect as EventListener)
    window.addEventListener('plan:updated', handlePlanUpdated as EventListener)
    console.log('Storyboard Production: Event listeners set up successfully')
  }

  // 加载用户的项目列表
  const userId = userStore.getCurrentUserId()
  if (userId) {
    await projectsStore.fetchByUser(userId)
  }

  // 初始化plan store
  plansStore.restoreSelectedPlan()

  // 添加额外的全局事件监听器，确保能接收到事件
  setTimeout(() => {
    console.log('Storyboard Production: Adding additional global event listener')
    if (typeof window !== 'undefined') {
      window.addEventListener('plan:updated', handlePlanUpdated as EventListener)
    }
  }, 1000)

  // 恢复项目选择
  restoreProjectSelection()

  // 获取所有可用的拍摄计划
  await getAllPlans()

  // 如果恢复了项目但没有plan选择，尝试获取该项目的拍摄计划
  if (selectedProject.value && !plansStore.selectedPlan) {
    console.log('Project restored but no plan selected, fetching project plans...')
    await fetchPlansForProject(selectedProject.value.id)
  } else if (selectedProject.value && plansStore.selectedPlan) {
    console.log('Project and plan already selected, no need to auto-select')
  }

  // 总是尝试恢复plan选择，确保页面间状态同步
  setTimeout(() => {
    const restored = plansStore.restoreSelectedPlan()
    if (restored && plansStore.selectedPlan) {
      console.log('Restored plan from sessionStorage:', plansStore.selectedPlan.title)
      // 检查恢复的plan是否属于当前项目
      const planBelongsToCurrentProject = availablePlans.value.some(plan => plan.id === plansStore.selectedPlan?.id)
      if (!planBelongsToCurrentProject) {
        console.log('Restored plan does not belong to current project, clearing it')
        plansStore.clearSelectedPlan()
      } else {
        console.log('Restored plan is valid, no need to auto-select')
        return // 如果恢复的plan有效，就不再进行自动选择
      }
    }

    // 只有在没有有效plan选择时才进行智能选择
    if (selectedProject.value && !plansStore.selectedPlan) {
      console.log('🚀 No valid plan restored, performing smart selection...')
      console.log('Selected project:', selectedProject.value?.title, 'Available plans:', availablePlans.value.length)
      if (availablePlans.value.length > 0) {
        const bestPlan = selectBestPlan(availablePlans.value)
        if (bestPlan) {
          console.log('🎯 Smart selection result:', bestPlan.scenes_title)
          selectPlan(bestPlan)
        } else {
          console.log('❌ No plan selected by smart selection')
        }
      } else {
        console.log('❌ No available plans for smart selection')
      }
    } else {
      console.log('✅ Plan already selected or no project:', {
        hasProject: !!selectedProject.value,
        hasPlan: !!plansStore.selectedPlan,
        projectTitle: selectedProject.value?.title,
        planTitle: plansStore.selectedPlan?.title
      })
    }
  }, 100)

  loadColumnOrder()

  // 只有在有plan选择时才获取镜头数据
  if (currentPlanId.value) {
    fetchLensData(false) // 不显示消息，因为这是页面初始化
  }
})

onUnmounted(() => {
  // 清理事件监听
  document.removeEventListener('mousemove', handleResize)
  document.removeEventListener('mouseup', stopResize)

  // 清理项目选择事件监听
  if (typeof window !== 'undefined') {
    window.removeEventListener('project:data:selected', handleProjectSelect as EventListener)
    window.removeEventListener('plan:updated', handlePlanUpdated as EventListener)
  }
})
</script>

<template>
  <div class="card_head">
    <div class="card_head_left">
      <b class="content_title" style="font-size: 23px">Creating Storyboards</b>

      <el-popover
        class="box-item"
        title="About Creating Storyboards"
        content="The basic unit of a storyboard is the shot.
         Here, you can refine the shot details in your own way."
        placement="top-start"
        width="60vh !important"
      >
        <template #reference>
          <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="currentColor" class="size-4 icon">
            <path fill-rule="evenodd" d="M15 8A7 7 0 1 1 1 8a7 7 0 0 1 14 0Zm-6 3.5a1 1 0 1 1-2 0 1 1 0 0 1 2 0ZM7.293 5.293a1 1 0 1 1 .99 1.667c-.459.134-1.033.566-1.033 1.29v.25a.75.75 0 1 0 1.5 0v-.115a2.5 2.5 0 1 0-2.518-4.153.75.75 0 1 0 1.061 1.06Z" clip-rule="evenodd"/>
          </svg>
        </template>
      </el-popover>

      <span v-if="plansStore.selectedPlanName" class="current-plan" style="color: #409EFF; font-weight: bold; margin-left: 16px;">Current: {{ plansStore.selectedPlanName }}</span>
    </div>

    <div class="card_head_right">
      <el-button type="primary" plain class="custom-pink-button"
                  :disabled="isNewShotDisabled" @click="addNewRow">
        <span class="qa_icon" aria-hidden="true">
          <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="currentColor" class="button_icon">
            <path d="M8.75 3.75a.75.75 0 0 0-1.5 0v3.5h-3.5a.75.75 0 0 0 0 1.5h3.5v3.5a.75.75 0 0 0 1.5 0v-3.5h3.5a.75.75 0 0 0 0-1.5h-3.5v-3.5Z"/>
          </svg>
        </span>
        New Shot
      </el-button>

      <el-dropdown trigger="click" @command="selectPlan" style="margin-left: 0.5vh">
        <el-button type="primary" plain class="custom-blue-button">
          <span class="qa_icon" aria-hidden="true">
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20" fill="currentColor" class="button_icon">
              <path fill-rule="evenodd" d="M15.988 3.012A2.25 2.25 0 0 1 18 5.25v6.5A2.25 2.25 0 0 1 15.75 14H13.5V7A2.5 2.5 0 0 0 11 4.5H8.128a2.252 2.252 0 0 1 1.884-1.488A2.25 2.25 0 0 1 12.25 1h1.5a2.25 2.25 0 0 1 2.238 2.012ZM11.5 3.25a.75.75 0 0 1 .75-.75h1.5a.75.75 0 0 1 .75.75v.25h-3v-.25Z" clip-rule="evenodd" />
              <path fill-rule="evenodd" d="M2 7a1 1 0 0 1 1-1h8a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1V7Zm2 3.25a.75.75 0 0 1 .75-.75h4.5a.75.75 0 0 1 0 1.5h-4.5a.75.75 0 0 1-.75-.75Zm0 3.5a.75.75 0 0 1 .75-.75h4.5a.75.75 0 0 1 0 1.5h-4.5a.75.75 0 0 1-.75-.75Z" clip-rule="evenodd" />
            </svg>
          </span>
          Select Plan
          <el-icon class="el-icon--right"><ArrowDown /></el-icon>
        </el-button>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item
              v-for="plan in availablePlans"
              :key="plan.id"
              :command="plan"
              :disabled="plansStore.selectedPlan?.id === plan.id"
            >
              <div class="plan-item">
                <span class="plan-title">{{ plan.scenes_title }}</span>
                <span class="plan-count">{{ plan.lenses_count }} shots</span>
              </div>
            </el-dropdown-item>
            <el-dropdown-item v-if="availablePlans.length === 0" disabled>
              No shooting plans available
            </el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>

      <el-button type="primary" plain class="custom-green-button"
                  :disabled="isExportDisabled" :loading="saving" @click="saveAllLenses">
        <span class="qa_icon" aria-hidden="true">
          <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20" fill="currentColor" class="button_icon">
            <path fill-rule="evenodd" d="M4.25 2A2.25 2.25 0 0 0 2 4.25v11.5A2.25 2.25 0 0 0 4.25 18h11.5A2.25 2.25 0 0 0 18 15.75V4.25A2.25 2.25 0 0 0 15.75 2H4.25ZM6 13.25V3.5h8v9.75a.75.75 0 0 1-1.064.681L10 12.576l-2.936 1.355A.75.75 0 0 1 6 13.25Z" clip-rule="evenodd" />
          </svg>
        </span>
        {{ saving ? 'Saving...' : 'Save' }}
        <span v-if="hasUnsavedChanges" class="unsaved-indicator">●</span>
      </el-button>

      <el-button type="primary" plain class="custom-yellow-button" :disabled="isExportDisabled" @click="exportData">
        <span class="qa_icon" aria-hidden="true">
          <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="currentColor" class="button_icon">
            <path d="M8 1a.75.75 0 0 1 .75.75V5h-1.5V1.75A.75.75 0 0 1 8 1ZM7.25 5v4.44L6.03 8.22a.75.75 0 0 0-1.06 1.06l2.5 2.5a.75.75 0 0 0 1.06 0l2.5-2.5a.75.75 0 1 0-1.06-1.06L8.75 9.44V5H11a2 2 0 0 1 2 2v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2h2.25Z" />
          </svg>
        </span>
        Export PDF/Excel
      </el-button>
    </div>
  </div>

  <!-- 加载状态 -->
  <div v-if="loading" class="loading-container">
    <div class="loading-content">
      <div class="loading-spinner"></div>
      <p class="loading-text">Loading lens data...</p>
    </div>
  </div>

  <!-- 未选择拍摄计划提示 -->
  <div v-else-if="!currentPlanId" class="no-plan-container">
    <div class="no-plan-content">
      <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor" class="no-plan-icon">
        <path fill-rule="evenodd" d="M12 2.25c-5.385 0-9.75 4.365-9.75 9.75s4.365 9.75 9.75 9.75 9.75-4.365 9.75-9.75S17.385 2.25 12 2.25ZM12 18a6 6 0 1 1 0-12 6 6 0 0 1 0 12Z" clip-rule="evenodd" />
        <path d="M12 8.25a.75.75 0 0 1 .75.75v3.75a.75.75 0 0 1-1.5 0V9a.75.75 0 0 1 .75-.75ZM12 15a.75.75 0 1 0 0-1.5.75.75 0 0 0 0 1.5Z" />
      </svg>
      <h3 class="no-plan-title">Please select a shooting plan first</h3>
      <p class="no-plan-description">Select a shooting plan in the "Shooting Plan" page, then switch to the "Storyboard Production" page to edit lens information.</p>
      <el-button type="primary" class="custom-pink-button" @click="$router.push({ path: '/project', query: { tab: 'plan' } })">
        Go to Select Shooting Plan
      </el-button>
    </div>
  </div>

  <!-- 镜头表容器 - 固定前两列版本 -->
  <div v-else class="shot-table-container">
    <div class="table-wrapper">
      <!-- 固定列部分 -->
      <div class="fixed-columns">
        <!-- 固定列表头 -->
        <div class="fixed-header">
          <div class="header-cell fixed-cell">Order</div>
          <div class="header-cell fixed-cell">Shot No</div>
        </div>

        <!-- 固定列内容 -->
        <div class="fixed-body">
          <div
            v-for="(item, index) in combinedShotList.filter(item => !item.is_deleted)"
            :key="item.id"
            class="fixed-row"
            :class="{ 'initial-lens': item.is_initial }"
            draggable="true"
            @dragstart="handleDragStart($event, item, index)"
            @dragend="handleDragEnd"
            @dragover="handleDragOver"
            @dragleave="handleDragLeave"
            @drop="handleDrop($event, index)"
          >
            <!-- 排序和删除按钮 -->
            <div class="cell fixed-cell action-buttons">
              <div class="drag-handle">
                <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="currentColor" class="drag-icon">
                  <path d="M2 3a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v1a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1V3zm0 4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v1a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1V7zm0 4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v1a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1v-1z"/>
                </svg>
              </div>
              <div class="delete-button" @click="deleteRow(item.id)" :disabled="combinedShotList.filter(item => !item.is_deleted).length <= 1">
                <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20" fill="currentColor" class="delete-icon">
                  <path fill-rule="evenodd" d="M8.75 1A2.75 2.75 0 0 0 6 3.75v.443c-.795.077-1.584.176-2.365.298a.75.75 0 1 0 .23 1.482l.149-.022.841 10.518A2.75 2.75 0 0 0 7.596 19h4.807a2.75 2.75 0 0 0 2.742-2.53l.841-10.52.149.023a.75.75 0 0 0 .23-1.482A41.03 41.03 0 0 0 14 4.193V3.75A2.75 2.75 0 0 0 11.25 1h-2.5ZM10 4c.84 0 1.673.025 2.5.075V3.75c0-.69-.56-1.25-1.25-1.25h-2.5c-.69 0-1.25.56-1.25 1.25v.325C8.327 4.025 9.16 4 10 4ZM8.58 7.72a.75.75 0 0 0-1.5.06l.3 7.5a.75.75 0 1 0 1.5-.06l-.3-7.5Zm4.34.06a.75.75 0 1 0-1.5-.06l-.3 7.5a.75.75 0 1 0 1.5.06l.3-7.5Z" clip-rule="evenodd" />
                </svg>
              </div>
            </div>
            <!-- 镜号 -->
            <div class="cell fixed-cell lens-no-cell" @mouseenter="showAddButtons(item.id)" @mouseleave="hideAddButtons(item.id)">
              <!-- 上方添加按钮 -->
              <div class="add-button-top" :class="{ 'visible': hoveredRowId === item.id }" @click="addRowAbove(item.id)" title="Add row above">
                <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="currentColor" class="add-icon">
                  <path d="M8.75 3.75a.75.75 0 0 0-1.5 0v3.5h-3.5a.75.75 0 0 0 0 1.5h3.5v3.5a.75.75 0 0 0 1.5 0v-3.5h3.5a.75.75 0 0 0 0-1.5h-3.5v-3.5Z"/>
                </svg>
              </div>

              <!-- 镜号文字 -->
              <div class="lens-no-content">
                <span class="lens-no-text">{{ item.lens_no }}</span>
                <span v-if="item.is_initial" class="initial-badge" title="Initial Shot">Initial</span>
              </div>

              <!-- 下方添加按钮 -->
              <div class="add-button-bottom" :class="{ 'visible': hoveredRowId === item.id }" @click="addRowBelow(item.id)" title="Add row below">
                <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="currentColor" class="add-icon">
                  <path d="M8.75 3.75a.75.75 0 0 0-1.5 0v3.5h-3.5a.75.75 0 0 0 0 1.5h3.5v3.5a.75.75 0 0 0 1.5 0v-3.5h3.5a.75.75 0 0 0 0-1.5h-3.5v-3.5Z"/>
                </svg>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 可滚动列部分 -->
      <div class="scrollable-columns">
        <!-- 可滚动表头 -->
        <div class="scrollable-header">
          <div
            v-for="(column, index) in columnConfig"
            :key="column.key"
            class="header-cell resizable"
            :style="{ width: columnWidths[column.key] + 'px' }"
            draggable="true"
            @dragstart="handleColumnDragStart($event, column.key, index)"
            @dragend="handleColumnDragEnd"
            @dragover="handleColumnDragOver"
            @dragleave="handleColumnDragLeave"
            @drop="handleColumnDrop($event, index)"
          >
            {{ column.label }}
            <div class="resize-handle" @mousedown="startResize($event, column.key)"></div>
          </div>
        </div>

        <!-- 可滚动内容 -->
        <div class="scrollable-body">
          <div
            v-for="(item, index) in combinedShotList.filter(item => !item.is_deleted)"
            :key="item.id"
            class="scrollable-row"
          >
            <!-- 动态渲染列 -->
            <template v-for="column in columnConfig" :key="column.key">
              <!-- 画面 -->
              <div v-if="column.key === 'storyboard'" class="cell image-cell" :style="{ width: columnWidths[column.key] + 'px' }">
                <div v-if="item.storyboard_image" class="image-preview">
                  <img :src="item.storyboard_image" alt="Storyboard" />
                </div>
                <div v-else class="image-placeholder" @click="triggerFileInput(item.id, 'storyboard_image')">
                  <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="currentColor" class="plus-icon">
                    <path d="M8.75 3.75a.75.75 0 0 0-1.5 0v3.5h-3.5a.75.75 0 0 0 0 1.5h3.5v3.5a.75.75 0 0 0 1.5 0v-3.5h3.5a.75.75 0 0 0 0-1.5h-3.5v-3.5Z"/>
                  </svg>
                </div>
                <input
                  type="file"
                  :id="`storyboard_image-${item.id}`"
                  accept="image/*"
                  @change="handleImageUpload($event, item.id, 'storyboard_image')"
                  style="display: none"
                />
              </div>

              <!-- 参考 -->
              <div v-else-if="column.key === 'reference'" class="cell image-cell" :style="{ width: columnWidths[column.key] + 'px' }">
                <div v-if="item.reference_image" class="image-preview">
                  <img :src="item.reference_image" alt="Reference" />
                </div>
                <div v-else class="image-placeholder" @click="triggerFileInput(item.id, 'reference_image')">
                  <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="currentColor" class="plus-icon">
                    <path d="M8.75 3.75a.75.75 0 0 0-1.5 0v3.5h-3.5a.75.75 0 0 0 0 1.5h3.5v3.5a.75.75 0 0 0 1.5 0v-3.5h3.5a.75.75 0 0 0 0-1.5h-3.5v-3.5Z"/>
                  </svg>
                </div>
                <input
                  type="file"
                  :id="`reference_image-${item.id}`"
                  accept="image/*"
                  @change="handleImageUpload($event, item.id, 'reference_image')"
                  style="display: none"
                />
              </div>

              <!-- Scenery -->
              <div v-else-if="column.key === 'scenery'" class="cell" :style="{ width: columnWidths[column.key] + 'px' }">
                <el-select v-model="item.scenery" placeholder="Enter content" size="small" class="borderless-select multiline-select" @change="handleFieldChange">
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

              <!-- 时长 -->
              <div v-else-if="column.key === 'duration'" class="cell" :style="{ width: columnWidths[column.key] + 'px' }">
                <el-input
                  v-model="item.duration_seconds"
                  placeholder="Enter content"
                  size="small"
                  class="borderless-input number-input"
                  @input="validateNumber($event, item, 'duration_seconds')"
                />
              </div>

              <!-- 内容 -->
              <div v-else-if="column.key === 'content'" class="cell" :style="{ width: columnWidths[column.key] + 'px' }">
                <el-input
                  v-model="item.content"
                  type="textarea"
                  placeholder="Enter content"
                  size="small"
                  :rows="1"
                  class="borderless-textarea"
                  @input="handleFieldChange"
                />
              </div>

              <!-- 备注 -->
              <div v-else-if="column.key === 'remark'" class="cell" :style="{ width: columnWidths[column.key] + 'px' }">
                <el-input
                  v-model="item.remark"
                  type="textarea"
                  placeholder="Enter content"
                  size="small"
                  :rows="1"
                  class="borderless-textarea"
                  @input="handleFieldChange"
                />
              </div>

              <!-- 场景预期 -->
              <div v-else-if="column.key === 'scenario'" class="cell" :style="{ width: columnWidths[column.key] + 'px' }">
                <el-input
                  v-model="item.scenario_expectations"
                  type="textarea"
                  placeholder="Enter content"
                  size="small"
                  :rows="1"
                  class="borderless-textarea"
                  @input="handleFieldChange"
                />
              </div>

              <!-- 声音 -->
              <div v-else-if="column.key === 'sound'" class="cell" :style="{ width: columnWidths[column.key] + 'px' }">
                <el-input
                  v-model="item.sound"
                  type="textarea"
                  placeholder="Enter content"
                  size="small"
                  :rows="1"
                  class="borderless-textarea"
                  @input="handleFieldChange"
                />
              </div>

              <!-- 摄像机角度 -->
              <div v-else-if="column.key === 'cameraAngle'" class="cell" :style="{ width: columnWidths[column.key] + 'px' }">
                <el-select v-model="item.camera_angle" placeholder="Enter content" size="small" class="borderless-select multiline-select" @change="handleFieldChange">
                  <el-option label="Eye Level" value="EYE" />
                  <el-option label="High Angle" value="HIGH" />
                  <el-option label="Low Angle" value="LOW" />
                  <el-option label="Dutch Angle" value="DUTCH" />
                  <el-option label="Over The Shoulder" value="OTS" />
                  <el-option label="Bird's Eye" value="BIRD" />
                </el-select>
              </div>

              <!-- 运镜 -->
              <div v-else-if="column.key === 'movement'" class="cell" :style="{ width: columnWidths[column.key] + 'px' }">
                <el-select v-model="item.movement_mirror" placeholder="Enter content" size="small" class="borderless-select multiline-select" @change="handleFieldChange">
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

              <!-- 摄像机装备 -->
              <div v-else-if="column.key === 'support'" class="cell" :style="{ width: columnWidths[column.key] + 'px' }">
                <el-select v-model="item.camera_support" placeholder="Enter content" size="small" class="borderless-select multiline-select" @change="handleFieldChange">
                  <el-option label="Tripod" value="TRIPOD" />
                  <el-option label="Dolly" value="DOLLY" />
                  <el-option label="Handheld" value="HANDHELD" />
                  <el-option label="Gimbal" value="GIMBAL" />
                  <el-option label="Drone" value="DRONE" />
                  <el-option label="Crane" value="CRANE" />
                </el-select>
              </div>

              <!-- 镜头焦段 -->
              <div v-else-if="column.key === 'focalLength'" class="cell" :style="{ width: columnWidths[column.key] + 'px' }">
                <el-input
                  v-model="item.focal_length"
                  placeholder="Enter content"
                  size="small"
                  class="borderless-input number-input"
                  @input="validateNumber($event, item, 'focal_length')"
                />
              </div>

              <!-- 动态列（用户自定义字段） -->
              <div v-else class="cell" :style="{ width: columnWidths[column.key] + 'px' }">
                <el-input
                  v-model="(item as any)[column.key]"
                  placeholder="Enter content"
                  size="small"
                  class="borderless-input"
                  @input="handleFieldChange"
                />
              </div>
            </template>
          </div>
        </div>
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
.content_title {
  cursor: default;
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
.custom-yellow-button {
  background-color: #ffe17a !important;
  border-color: #ffe17a !important;
  color: #333 !important;
  border-radius: 10px !important;
}
.custom-yellow-button:hover {
  background-color: #ffd700 !important;
  border-color: #ffd700 !important;
  color: white !important;
}

.custom-green-button {
  background-color: #5cb85c !important;
  border-color: #5cb85c !important;
  color: white !important;
  border-radius: 10px !important;
}
.custom-green-button:hover {
  background-color: #5daf34 !important;
  border-color: #5daf34 !important;
  color: white !important;
}

.unsaved-indicator {
  color: #ff6b6b;
  font-size: 12px;
  margin-left: 4px;
}

/* 按钮内容居中 - 使用更强的选择器 */
:deep(.custom-blue-button),
:deep(.custom-pink-button),
:deep(.custom-yellow-button) {
  display: flex !important;
  align-items: center !important;
  justify-content: center !important;
  text-align: center !important;
}

:deep(.custom-blue-button .el-button__content),
:deep(.custom-pink-button .el-button__content),
:deep(.custom-yellow-button .el-button__content) {
  display: flex !important;
  align-items: center !important;
  justify-content: center !important;
  width: 100% !important;
  gap: 8px !important;
}

:deep(.custom-blue-button .qa_icon),
:deep(.custom-pink-button .qa_icon),
:deep(.custom-yellow-button .qa_icon) {
  display: flex !important;
  align-items: center !important;
  justify-content: center !important;
  flex-shrink: 0 !important;
}

:deep(.custom-blue-button .button_icon),
:deep(.custom-pink-button .button_icon),
:deep(.custom-yellow-button .button_icon) {
  width: 16px !important;
  height: 16px !important;
}

:deep(.custom-blue-button .el-icon--right),
:deep(.custom-pink-button .el-icon--right),
:deep(.custom-yellow-button .el-icon--right) {
  margin-left: 4px !important;
  flex-shrink: 0 !important;
  color: white !important;
}

.custom-pink-button:disabled:hover,
.custom-blue-button:disabled:hover,
.custom-yellow-button:disabled:hover {
  background-color: inherit !important;
  border-color: inherit !important;
  color: inherit !important;
}

/* 项目下拉菜单样式 */
.project-item {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.project-title {
  font-weight: 600;
  color: #333;
}

.project-type {
  font-size: 12px;
  color: #666;
}

.card_head {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  gap: 1vh;
}
.card_head_left {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 1vh;
}
.card_head_right {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 0.5vh;
}

/* 加载容器样式 */
.loading-container {
  background: white;
  border-radius: 12px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
  border: 1px solid #e0e0e0;
  margin: 2vh;
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 200px;
}

.loading-content {
  text-align: center;
  padding: 2vh;
}

.loading-spinner {
  width: 40px;
  height: 40px;
  border: 4px solid #f3f3f3;
  border-top: 4px solid #f59fc2;
  border-radius: 50%;
  animation: spin 1s linear infinite;
  margin: 0 auto 1vh auto;
}

.loading-text {
  color: #6c757d;
  font-size: 16px;
  margin: 0;
}

@keyframes spin {
  0% { transform: rotate(0deg); }
  100% { transform: rotate(360deg); }
}

/* 未选择拍摄计划提示样式 */
.no-plan-container {
  background: white;
  border-radius: 12px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
  border: 1px solid #e0e0e0;
  margin: 2vh;
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: calc(100vh - 200px);
  height: calc(100vh - 200px);
}

.no-plan-content {
  text-align: center;
  padding: 4vh;
  max-width: 500px;
}

.no-plan-content .custom-pink-button {
  margin: 0 auto;
  display: block;
}

.no-plan-icon {
  width: 80px;
  height: 80px;
  color: #f59fc2;
  margin-bottom: 2vh;
}

.no-plan-title {
  font-size: 24px;
  color: #495057;
  margin-bottom: 1vh;
  font-weight: 600;
}

.no-plan-description {
  font-size: 16px;
  color: #6c757d;
  line-height: 1.6;
  margin-bottom: 3vh;
}

/* 镜头表容器 - 固定列版本 */
.shot-table-container {
  background: white;
  border-radius: 12px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
  border: 1px solid #e0e0e0;
  max-height: 80vh;
  overflow: auto;
  position: relative;
}

/* 表格包装器 */
.table-wrapper {
  display: flex;
  min-height: 90px;
}

/* 固定列部分 */
.fixed-columns {
  position: sticky;
  left: 0;
  z-index: 20;
  border-right: 2px solid #e9ecef;
}

/* 固定列表头 */
.fixed-header {
  display: grid;
  grid-template-columns: 60px 80px;
  background: #f8f9fa;
  border-bottom: 2px solid #e9ecef;
  font-weight: 600;
  color: #495057;
}

/* 固定列内容 */
.fixed-body {
  min-height: 60px;
}

/* 固定行 */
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

/* 可滚动列部分 */
.scrollable-columns {
  flex: 1;
}

/* 可滚动表头 */
.scrollable-header {
  display: flex;
  background: #f8f9fa;
  border-bottom: 2px solid #e9ecef;
  font-weight: 600;
  color: #495057;
}

/* 可调节列宽 */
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

/* 可滚动内容 */
.scrollable-body {
  min-height: 60px;
}

/* 可滚动行 */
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

/* 表头单元格 */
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

/* 固定单元格 */
.fixed-cell {
  border-right: 1px solid #e9ecef;
}

/* 单元格 */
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

/* 无边框输入框样式 */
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

/* 无边框数字输入框样式 */
.borderless-input-number {
  width: 100%;
}

.borderless-input-number :deep(.el-input-number) {
  width: 100%;
}

.borderless-input-number :deep(.el-input-number .el-input__wrapper) {
  border: none !important;
  box-shadow: none !important;
  background: transparent !important;
  padding: 0 !important;
}

.borderless-input-number :deep(.el-input-number .el-input__inner) {
  text-align: center;
  font-size: 12px;
  color: #6c757d;
  padding: 8px 4px;
  border-radius: 4px;
  transition: all 0.2s ease;
}

.borderless-input-number :deep(.el-input-number .el-input__inner):focus {
  background-color: rgba(0, 0, 0, 0.05);
  color: #495057;
}

.borderless-input-number :deep(.el-input-number .el-input__inner)::placeholder {
  font-size: 11px;
  color: #adb5bd;
}

.borderless-input-number :deep(.el-input-number .el-input-number__increase),
.borderless-input-number :deep(.el-input-number .el-input-number__decrease) {
  display: none;
}

/* 无边框文本域样式 */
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

/* 无边框选择框样式 */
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

/* 下拉菜单样式 */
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

/* 多行选择框样式 */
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

/* 操作按钮区域 */
.action-buttons {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
  padding: 8px 4px;
}

/* 拖拽手柄 */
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

/* 删除按钮 */
.delete-button {
  cursor: pointer;
  transition: all 0.2s ease;
  padding: 4px;
  border-radius: 4px;
  opacity: 0.6;
}

.delete-button:hover {
  opacity: 1;
  background-color: rgba(220, 38, 38, 0.1);
}

.delete-button:disabled {
  cursor: not-allowed;
  opacity: 0.3;
}

.delete-button:disabled:hover {
  background-color: transparent;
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

.delete-icon {
  width: 16px;
  height: 16px;
  color: #6c757d;
  transition: color 0.2s ease;
}

.delete-button:hover .delete-icon {
  color: #495057;
}

.delete-button:disabled .delete-icon {
  color: #9ca3af;
}

/* 拖拽时的样式 */
.fixed-row[draggable="true"] {
  cursor: move;
  transition: all 0.2s ease;
}

.fixed-row.dragging {
  opacity: 0.5;
  background: #e3f2fd !important;
  transform: rotate(2deg);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
}

.fixed-row.drag-over {
  border-top: 2px solid #007bff;
}

/* 列拖拽样式 */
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

/* 初始镜头样式 */
.fixed-row.initial-lens {
  background: linear-gradient(135deg, #fef3c7, #fde68a) !important;
  border-left: 4px solid #f59e0b;
}

.fixed-row.initial-lens:nth-child(odd) {
  background: linear-gradient(135deg, #fef3c7, #fde68a) !important;
}

.fixed-row.initial-lens:nth-child(even) {
  background: linear-gradient(135deg, #fef3c7, #fde68a) !important;
}

.fixed-row.initial-lens:hover {
  background: linear-gradient(135deg, #fde68a, #fcd34d) !important;
}

/* 镜号列悬停添加按钮样式 */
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

.initial-badge {
  font-size: 10px;
  color: #92400e;
  background: #fbbf24;
  padding: 1px 4px;
  border-radius: 8px;
  font-weight: 600;
  white-space: nowrap;
}

.lens-no-text {
  display: block;
  transition: opacity 0.2s ease;
  z-index: 2;
}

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


.lens-no-cell:hover .lens-no-text {
  opacity: 0.7;
}

/* 图片单元格 */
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


/* Element Plus 组件样式调整 */
:deep(.el-input) {
  width: 100%;
}

:deep(.el-input__wrapper) {
  border-radius: 4px;
  border: 1px solid #e9ecef;
}

:deep(.el-input__wrapper:hover) {
  border-color: #f59fc2;
}

:deep(.el-input__wrapper.is-focus) {
  border-color: #f59fc2;
  box-shadow: 0 0 0 2px rgba(245, 159, 194, 0.2);
}

:deep(.el-input-number) {
  width: 100%;
}

:deep(.el-input-number .el-input__wrapper) {
  border-radius: 4px;
}

/* 滚动条样式 */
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

/* 响应式设计 */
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

  .scrollable-header {
    grid-template-columns: 100px 100px 80px 80px 150px 120px 100px 80px 100px 80px 100px 100px;
    min-width: 1200px;
  }

  .scrollable-row {
    grid-template-columns: 100px 100px 80px 80px 150px 120px 100px 80px 100px 80px 100px 100px;
    min-width: 1200px;
  }

  .header-cell,
  .cell {
    padding: 8px 6px;
    font-size: 12px;
  }
}

/* 数字输入框特殊样式 */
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

  .scrollable-header {
    grid-template-columns: 80px 80px 60px 60px 120px 100px 80px 60px 80px 60px 80px 80px;
    min-width: 1000px;
  }

  .scrollable-row {
    grid-template-columns: 80px 80px 60px 60px 120px 100px 80px 60px 80px 60px 80px 80px;
    min-width: 1000px;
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
</style>
