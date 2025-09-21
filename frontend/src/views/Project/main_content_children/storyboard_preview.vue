<script setup lang="ts">
import { ref, onMounted, computed, onUnmounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getPlanLenses, getProjectPlans, createLens, deleteLens, type LensDTO, type ShootingPlanDTO } from '@/api/plans'
import { EditPen, Delete, ArrowDown } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { usePlanSelection } from '@/composables/usePlanSelection'
import { useProjectsStore } from '@/stores/projects'
import { useUserStore } from '@/stores/user'
import { usePlansStore } from '@/stores/plans'

// Shot list data structure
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

// 镜头表数据
const shotList = ref<ShotItem[]>([])
const loading = ref(false)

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
  console.log('Preview: currentPlanId changed from', oldPlanId, 'to', newPlanId)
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
  const query: any = { tab: 'storyboard' }
  if (route.query.planId !== plan.id.toString()) {
    query.planId = plan.id.toString()
  }

  router.push({ path: '/project', query })

  // 保存最近使用的plan
  saveRecentPlan(plan)

  // Refetch lens data
  fetchLenses()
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

// 获取镜头数据
// 获取镜头数据
const fetchLenses = async (showMessage = true) => {
  if (!currentPlanId.value) return

  loading.value = true
  try {
    const response = await getPlanLenses(currentPlanId.value)
    if (response.code === 200 && response.data) {
      shotList.value = response.data.map(lens => convertLensToShotItem(lens, response.data))
      if (showMessage) {
        ElMessage.success(`Successfully loaded ${shotList.value.length} ${shotList.value.length === 1 ? 'shot' : 'shots'}`)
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
      shotList.value = response.data.map(lens => convertLensToShotItem(lens, response.data))
      if (showMessage) {
        ElMessage.success(`Successfully loaded ${shotList.value.length} ${shotList.value.length === 1 ? 'shot' : 'shots'}`)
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

// Add new shot
const addNewShot = async () => {
  if (!currentPlanId.value) {
    ElMessage.warning('Please select a shooting plan first')
    return
  }

  try {
    // 先获取最新的镜头数据来计算正确的 order_index
    const lensResponse = await getPlanLenses(currentPlanId.value)
    if (lensResponse.code !== 200 || !lensResponse.data) {
      ElMessage.error('Failed to get current lens data')
      return
    }

    // 计算新的镜头编号和顺序
    const existingLenses = lensResponse.data
    const maxOrder = existingLenses.length ? Math.max(...existingLenses.map(i => i.order_index)) : 0
    const newOrderIndex = maxOrder + 1
    const newLensNo = (existingLenses.length + 1).toString()

    // 准备新镜头数据 - 让后端自动计算 order_index
    const newShotData = {
      shooting_plan_id: currentPlanId.value,
      lens_no: newLensNo,
      scenery: undefined, // 不设置默认值，保持undefined
      camera_angle: undefined, // 不设置默认值，保持undefined
      movement_mirror: undefined, // 不设置默认值，保持undefined
      camera_support: undefined, // 不设置默认值，保持undefined
      focal_length: undefined, // 不设置默认值，保持undefined
      duration_seconds: 0,
      content: '',
      remark: '',
      scenario_expectations: '',
      sound: '',
      storyboard_image: undefined,
      reference_image: undefined
    }

    // 调用后端 API 创建新镜头
    const response = await createLens(newShotData)

    if (response.code === 201 && response.data) {
      // 重新获取镜头数据以确保数据同步和正确的排序
      await fetchLensData(false) // 不显示成功消息
      ElMessage.success(`Successfully added new shot`)
    } else {
      ElMessage.error('Failed to create new shot')
    }
  } catch (error) {
    console.error('Failed to create new shot:', error)
    ElMessage.error('Failed to create new shot')
  }
}

// 导出功能 - 跳转到Export页面
const exportData = () => {
  if (!currentPlanId.value) {
    ElMessage.warning('Please select a shooting plan first')
    return
  }

  // 跳转到Export页面，传递故事板预览相关参数
  router.push({
    path: '/export',
    query: {
      type: 'storyboard_preview',
      planId: currentPlanId.value.toString(),
      projectId: selectedProject.value?.id?.toString(),
      planName: plansStore.selectedPlanName
    }
  })
}

// Delete shot
const deleteShot = async (shotId: number) => {
  const activeShots = shotList.value.filter(item => !item.is_deleted)
  if (activeShots.length <= 1) {
    ElMessage.warning('At least one shot must be kept!')
    return
  }

  try {
    // 调用后端API进行软删除
    const response = await deleteLens(shotId)
    if (response.code === 200) {
      // 从前端列表中移除该shot
      const shotIndex = shotList.value.findIndex(item => item.id === shotId)
      if (shotIndex !== -1) {
        shotList.value.splice(shotIndex, 1)
      }

      // 重新获取镜头数据以确保数据同步
      await fetchLensData(false) // 不显示成功消息

      ElMessage.success(`Successfully deleted shot`)
    } else {
      ElMessage.error('Failed to delete shot')
    }
  } catch (error) {
    console.error('Failed to delete shot:', error)
    ElMessage.error('Failed to delete shot')
  }
}

// Update shot numbers
const updateShotNumbers = () => {
  const activeShots = shotList.value.filter(item => !item.is_deleted)
  activeShots.forEach((shot, index) => {
    shot.order_index = index + 1
    shot.lens_no = (index + 1).toString()
  })
}

// Card collapse state - default all cards are expanded
const collapsedCards = ref<Set<number>>(new Set())


// Toggle card collapse state
const toggleCardCollapse = (shotId: number) => {
  if (collapsedCards.value.has(shotId)) {
    collapsedCards.value.delete(shotId)
  } else {
    collapsedCards.value.add(shotId)
  }
}

// Check if card is collapsed
const isCardCollapsed = (shotId: number) => {
  return collapsedCards.value.has(shotId)
}

// Get shot size label display
const getShotSizeLabel = (shotSize: string | undefined) => {
  if (!shotSize) return ''
  const labels: { [key: string]: string } = {
    'ECU': 'Extreme Close Up',
    'CU': 'Close Up',
    'MCU': 'Medium Close Up',
    'MCS': 'Medium Close Shot',
    'MS': 'Medium Shot',
    'MFS': 'Medium Full Shot',
    'MLS': 'Medium Long Shot',
    'LS': 'Long Shot',
    'ELS': 'Extreme Long Shot'
  }
  return labels[shotSize] || shotSize
}

// Get camera angle label display
const getCameraAngleLabel = (angle: string | undefined) => {
  if (!angle) return ''
  const labels: { [key: string]: string } = {
    'EYE': 'Eye Level',
    'HIGH': 'High Angle',
    'LOW': 'Low Angle',
    'DUTCH': 'Dutch Angle',
    'OTS': 'Over The Shoulder',
    'BIRD': "Bird's Eye"
  }
  return labels[angle] || angle
}

// Get camera movement label display
const getMovementLabel = (movement: string | undefined) => {
  if (!movement) return ''
  const labels: { [key: string]: string } = {
    'STATIC': 'Static',
    'PAN': 'Pan',
    'TILT': 'Tilt',
    'TRUCK': 'Truck',
    'PEDESTAL': 'Pedestal',
    'DOLLY': 'Dolly',
    'ZOOM': 'Zoom',
    'FOLLOW': 'Follow',
    'PULL_BACK': 'Pull Back',
    'ARC': 'Arc',
    'TRACKING': 'Tracking'
  }
  return labels[movement] || movement
}

// Get camera support label display
const getCameraSupportLabel = (support: string) => {
  const labels: { [key: string]: string } = {
    'TRIPOD': 'Tripod',
    'DOLLY': 'Dolly',
    'HANDHELD': 'Handheld',
    'GIMBAL': 'Gimbal',
    'DRONE': 'Drone',
    'CRANE': 'Crane'
  }
  return labels[support] || support
}

// Edit shot - 跳转到Storyboard Production页面
const editShot = (shotId: number) => {
  // 跳转到Storyboard Production页面，并传递shotId参数
  router.push({
    path: '/project',
    query: {
      tab: 'board',
      shotId: shotId.toString(),
      planId: currentPlanId.value?.toString()
    }
  })
}


// Handle image upload
const handleImageUpload = (shotId: number) => {
  const input = document.createElement('input')
  input.type = 'file'
  input.accept = 'image/*'
  input.onchange = (event) => {
    const file = (event.target as HTMLInputElement).files?.[0]
    if (file) {
      const reader = new FileReader()
      reader.onload = (e) => {
        const shot = shotList.value.find(item => item.id === shotId)
        if (shot && e.target) {
          shot.storyboard_image = e.target.result as string
          ElMessage.success('Image uploaded successfully!')
        }
      }
      reader.readAsDataURL(file)
    }
  }
  input.click()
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
        console.log('Storyboard Preview: Project restored from sessionStorage:', project.title)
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
  console.log('Storyboard Preview: Plan updated event received!')
  console.log('Storyboard Preview: Plan updated:', planId, updatedPlan)
  console.log('Storyboard Preview: Current plansStore.selectedPlan before update:', plansStore.selectedPlan)

  // 使用plan store更新plan数据
  plansStore.updatePlan(planId, updatedPlan)

  console.log('Storyboard Preview: Current plansStore.selectedPlan after update:', plansStore.selectedPlan)
  console.log('Storyboard Preview: Current plansStore.selectedPlanName after update:', plansStore.selectedPlanName)

  // 更新availablePlans列表中的对应plan
  const planIndex = availablePlans.value.findIndex(plan => plan.id === planId)
  if (planIndex !== -1) {
    availablePlans.value[planIndex] = updatedPlan
    console.log('Storyboard Preview: Updated plan in availablePlans list')
  }
}

// 处理项目选择事件
const handleProjectSelect = async (event: Event) => {
  const customEvent = event as CustomEvent
  const { project } = customEvent.detail
  console.log('Storyboard Preview: Project selected:', project)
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
    shotList.value = []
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
  // 确保所有卡片默认展开
  collapsedCards.value.clear()
  console.log('Storyboard Preview component mounted successfully!')

  // 监听项目选择事件
  if (typeof window !== 'undefined') {
    console.log('Storyboard Preview: Setting up event listeners')
    window.addEventListener('project:data:selected', handleProjectSelect as EventListener)
    window.addEventListener('plan:updated', handlePlanUpdated as EventListener)
    console.log('Storyboard Preview: Event listeners set up successfully')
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
    console.log('Storyboard Preview: Adding additional global event listener')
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

  // 只有在有plan选择时才获取镜头数据
  if (currentPlanId.value) {
    fetchLensData(false) // 不显示消息，因为这是页面初始化
  }
})

onUnmounted(() => {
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
      <b class="content_title" style="font-size: 23px">Preview Planned Shots</b>

      <el-popover
        class="box-item"
        title="About Preview Planned Shots"
        content="In storyboard mode, you can view the story in a comic-strip style to check its overall flow and make adjustments as needed."
        placement="top-start"
        width="60vh !important"
      >
        <template #reference>
          <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="currentColor"
               class="size-4 icon">
            <path fill-rule="evenodd"
                  d="M15 8A7 7 0 1 1 1 8a7 7 0 0 1 14 0Zm-6 3.5a1 1 0 1 1-2 0 1 1 0 0 1 2 0ZM7.293 5.293a1 1 0 1 1 .99 1.667c-.459.134-1.033.566-1.033 1.29v.25a.75.75 0 1 0 1.5 0v-.115a2.5 2.5 0 1 0-2.518-4.153.75.75 0 1 0 1.061 1.06Z"
                  clip-rule="evenodd"/>
          </svg>
        </template>
      </el-popover>

      <span v-if="plansStore.selectedPlanName" class="current-plan" style="color: #409EFF; font-weight: bold; margin-left: 16px;">Current: {{ plansStore.selectedPlanName }}</span>
    </div>

    <div class="card_head_right">
      <el-button type="primary" plain class="custom-pink-button"
                  :disabled="isNewShotDisabled" @click="addNewShot">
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

      <el-button type="primary" plain class="custom-yellow-button"
                  :disabled="isExportDisabled" @click="exportData">
        <span class="qa_icon" aria-hidden="true">
          <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="currentColor" class="button_icon">
            <path d="M8 1a.75.75 0 0 1 .75.75V5h-1.5V1.75A.75.75 0 0 1 8 1ZM7.25 5v4.44L6.03 8.22a.75.75 0 0 0-1.06 1.06l2.5 2.5a.75.75 0 0 0 1.06 0l2.5-2.5a.75.75 0 1 0-1.06-1.06L8.75 9.44V5H11a2 2 0 0 1 2 2v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2h2.25Z" />
          </svg>
        </span>
        Export PDF/Image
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
      <p class="no-plan-description">Select a shooting plan in the "Shooting Plan" page, then switch to the "Storyboard Preview" page to preview lens information.</p>
      <el-button type="primary" class="custom-pink-button" @click="$router.push({ path: '/project', query: { tab: 'plan' } })">
        Go to Select Shooting Plan
      </el-button>
    </div>
  </div>

  <div v-else class="preview_content">
    <!-- 当没有镜头内容时显示空状态 -->
    <div v-if="shotList.filter(item => !item.is_deleted).length === 0" class="empty-state-container">
      <el-empty description="No shots available">
        <el-button type="primary" class="custom-pink-button" @click="addNewShot">
          <span class="qa_icon" aria-hidden="true">
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="currentColor" class="button_icon">
              <path d="M8.75 3.75a.75.75 0 0 0-1.5 0v3.5h-3.5a.75.75 0 0 0 0 1.5h3.5v3.5a.75.75 0 0 0 1.5 0v-3.5h3.5a.75.75 0 0 0 0-1.5h-3.5v-3.5Z"/>
            </svg>
          </span>
          Add First Shot
        </el-button>
      </el-empty>
    </div>

    <!-- 当有镜头内容时显示镜头网格 -->
    <div v-else class="shots-grid">
      <div
        v-for="(item, index) in shotList.filter(item => !item.is_deleted)"
        :key="item.id"
        class="shot-card"
        :class="{ 'collapsed': isCardCollapsed(item.id), 'initial-lens': item.is_initial }"
      >
        <!-- Shot title and action buttons -->
        <div class="shot-header">
          <div class="shot-title-container">
            <span class="shot-title">Shot {{ item.lens_no }}</span>
            <span v-if="item.is_initial" class="initial-badge" title="Initial lens">Initial</span>
          </div>
          <div class="header-actions">
            <button class="action-button edit-button" @click="editShot(item.id)" title="Edit">
              <el-icon class="action-icon">
                <EditPen />
              </el-icon>
            </button>
            <button class="action-button delete-button" @click="deleteShot(item.id)" title="Delete">
              <el-icon class="action-icon">
                <Delete />
              </el-icon>
            </button>
          </div>
        </div>

        <!-- Image area -->
        <div class="shot-image-container">
          <div v-if="item.storyboard_image" class="shot-image">
            <img :src="item.storyboard_image" :alt="`Shot ${item.lens_no}`" />
          </div>
          <div v-else class="image-placeholder" @click="handleImageUpload(item.id)">
            <div class="placeholder-content">
              <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20" fill="currentColor" class="upload-icon">
                <path fill-rule="evenodd" d="M1 5.25A2.25 2.25 0 0 1 3.25 3h13.5A2.25 2.25 0 0 1 19 5.25v9.5A2.25 2.25 0 0 1 16.75 17H3.25A2.25 2.25 0 0 1 1 14.75v-9.5Zm1.5 5.81v3.69c0 .414.336.75.75.75h13.5a.75.75 0 0 0 .75-.75v-2.69l-2.22-2.219a.75.75 0 0 0-1.06 0l-1.91 1.909.47.47a.75.75 0 1 1-1.06 1.06L6.53 8.091a.75.75 0 0 0-1.06 0l-2.97 2.97ZM12 7a1 1 0 1 1-2 0 1 1 0 0 1 2 0Z" clip-rule="evenodd" />
              </svg>
              <span class="placeholder-text">Click to add image</span>
              <span class="placeholder-hint">Supports JPG, PNG formats</span>
            </div>
          </div>
        </div>

        <!-- Tags area -->
        <div class="shot-tags">
          <span v-if="item.scenery" class="tag shot-type-tag">
            {{ getShotSizeLabel(item.scenery) }}
          </span>
          <span v-if="item.scenario_expectations" class="tag scenario-tag">
            {{ item.scenario_expectations }}
          </span>
          <span v-if="item.movement_mirror" class="tag movement-tag">
            {{ getMovementLabel(item.movement_mirror) }}
          </span>
        </div>

        <!-- Collapsible content area -->
        <div class="collapsible-content" :class="{ 'collapsed': isCardCollapsed(item.id) }">
          <!-- Shot detailed information -->
          <div class="shot-details">
            <div class="detail-row">
              <span class="detail-label">Focal Length:</span>
              <span class="detail-value" :class="{ 'no-content': !item.focal_length }">
                {{ item.focal_length != null ? item.focal_length + 'mm' : 'Null' }}
              </span>
            </div>

            <div class="detail-row">
              <span class="detail-label">Camera Angle:</span>
              <span class="detail-value" :class="{ 'no-content': !item.camera_angle }">
                {{ item.camera_angle != null ? getCameraAngleLabel(item.camera_angle) : 'Null' }}
              </span>
            </div>

            <div class="detail-row">
              <span class="detail-label">Duration (seconds):</span>
              <span class="detail-value" :class="{ 'no-content': !item.duration_seconds }">
                {{ item.duration_seconds != null ? item.duration_seconds + 's' : 'Null' }}
              </span>
            </div>

            <div class="detail-row">
              <span class="detail-label">Sound:</span>
              <span class="detail-value" :class="{ 'no-content': !item.sound }">
                {{ item.sound || 'Null' }}
              </span>
            </div>

            <div class="detail-row">
              <span class="detail-label">Camera Support:</span>
              <span class="detail-value" :class="{ 'no-content': !item.camera_support }">
                {{ item.camera_support ? getCameraSupportLabel(item.camera_support) : 'Null' }}
              </span>
            </div>
          </div>

          <!-- Content area -->
          <div class="shot-content">
            <div class="content-section">
              <span class="content-label">Content:</span>
              <div class="content-box">
                <div v-if="item.content" class="content-text">{{ item.content }}</div>
                <div v-else class="no-content">Null</div>
              </div>
            </div>

            <!-- Remark content -->
            <div class="content-section">
              <span class="content-label">Remark:</span>
              <div class="content-box">
                <div v-if="item.remark && item.remark !== 'none'" class="remark-text">{{ item.remark }}</div>
                <div v-else class="no-content">Null</div>
              </div>
            </div>
          </div>
        </div>

        <!-- Collapse/Expand button -->
        <div class="shot-footer">
          <button class="collapse-button" @click="toggleCardCollapse(item.id)">
            <span class="collapse-text">{{ isCardCollapsed(item.id) ? 'Expand' : 'Collapse' }}</span>
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="currentColor" class="collapse-icon" :class="{ 'rotated': !isCardCollapsed(item.id) }">
              <path fill-rule="evenodd" d="M4.22 6.22a.75.75 0 0 1 1.06 0L8 8.94l2.72-2.72a.75.75 0 1 1 1.06 1.06L8.53 10.53a.75.75 0 0 1-1.06 0L4.22 7.28a.75.75 0 0 1 0-1.06Z" clip-rule="evenodd"/>
            </svg>
          </button>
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

.preview_content {
  background: transparent;
  height: 80vh;
  overflow-y: auto;
  overflow-x: hidden;
  border-radius: 15px;
}

/* 空状态容器 */
.empty-state-container {
  display: flex;
  justify-content: center;
  align-items: center;
  min-height: 60vh;
  padding: 2vh;
}

/* 镜头网格布局 */
.shots-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 2vh;
  padding: 1vh 0;
  align-items: start; /* 确保卡片从顶部对齐 */
}

/* 镜头卡片 */
.shot-card {
  background: white;
  border-radius: 16px;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.08);
  border: 1px solid #e5e7eb;
  overflow: hidden;
  transition: all 0.5s cubic-bezier(0.4, 0, 0.2, 1);
  display: flex;
  flex-direction: column;
  min-height: 45vh;
  position: relative;
}

/* 初始镜头样式 */
.shot-card.initial-lens {
  background: linear-gradient(135deg, #fef3c7, #fde68a);
  border: 2px solid #f59e0b;
  box-shadow: 0 4px 20px rgba(245, 158, 11, 0.15);
}

.shot-card.initial-lens:hover {
  background: linear-gradient(135deg, #fde68a, #fcd34d);
  border-color: #d97706;
  transform: translateY(-4px);
  box-shadow: 0 8px 32px rgba(245, 158, 11, 0.25);
}

.shot-card:hover {
  transform: translateY(-4px);
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.12);
  border-color: #f59fc2;
}

/* 镜头标题区域 */
.shot-header {
  padding: 1.5vh;
  border-bottom: 1px solid #e9ecef;
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: #f8f9fa;
  flex-shrink: 0;
}

.shot-title-container {
  display: flex;
  align-items: center;
  gap: 8px;
}

.shot-title {
  font-size: 1.6vh;
  font-weight: 600;
  color: #495057;
}

.initial-badge {
  font-size: 10px;
  color: #92400e;
  background: #fbbf24;
  padding: 2px 6px;
  border-radius: 8px;
  font-weight: 600;
  white-space: nowrap;
}

.header-actions {
  display: flex;
  gap: 0.5vh;
}

.action-button {
  background: none;
  border: none;
  cursor: pointer;
  padding: 0.5vh;
  border-radius: 6px;
  transition: all 0.2s ease;
  display: flex;
  align-items: center;
  justify-content: center;
}

.action-button:hover {
  transform: scale(1.1);
}

.edit-button:hover {
  background: rgba(245, 159, 194, 0.1);
}

.delete-button:hover {
  background: rgba(220, 38, 38, 0.1);
}

.action-icon {
  width: 1.6vh;  height: 1.6vh;  color: #6c757d;
  transition: color 0.2s ease;
}

.edit-button:hover .action-icon {
  color: #f59fc2;
}

.delete-button:hover .action-icon {
  color: #dc2626;
}

/* 标签区域 */
.shot-tags {
  padding: 0 1.5vh 1vh 1.5vh;
  display: flex;
  gap: 0.5vh;
  flex-wrap: wrap;
  flex-shrink: 0;
}

.tag {
  padding: 0.3vh 0.8vh;
  border-radius: 1.2vh;
  font-size: 1.2vh;
  font-weight: 500;
  color: white;
  white-space: nowrap;
}

.shot-type-tag {
  background: linear-gradient(135deg, #f59fc2, #f472b6);
  box-shadow: 0 2px 8px rgba(245, 159, 194, 0.25);
}

.scenario-tag {
  background: linear-gradient(135deg, #a78bfa, #8b5cf6);
  box-shadow: 0 2px 8px rgba(167, 139, 250, 0.25);
}

.movement-tag {
  background: linear-gradient(135deg, #60a5fa, #3b82f6);
  box-shadow: 0 2px 8px rgba(96, 165, 250, 0.25);
}

/* 图片区域 */
.shot-image-container {
  width: calc(100% - 2vh);
  position: relative;
  background: #f8f9fa;
  border-radius: 0.8vh;  margin: 1vh auto;
  aspect-ratio: 16/9;  flex-shrink: 0;
}

.shot-image {
  width: 100%;
  height: 100%;
  border-radius: 0.8vh;  overflow: hidden;
}

.shot-image img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  transition: transform 0.3s ease;
}

.shot-card:hover .shot-image img {
  transform: scale(1.05);
}

/* 图片占位符 */
.shot-image-container .image-placeholder {
  width: 100%;
  height: 100%;
  background: linear-gradient(135deg, #f8fafc, #f1f5f9);
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: all 0.3s ease;
  border-radius: 0.5vh;  position: relative;
}

.shot-image-container .image-placeholder:hover {
  border-color: #8b5cf6;
  background: linear-gradient(135deg, #f3e8ff, #ede9fe);
  transform: scale(1.02);
}

.shot-image-container .image-placeholder:hover .upload-icon {
  color: #8b5cf6;
  transform: scale(1.1);
}

.placeholder-content {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.8vh;  text-align: center;
}

.upload-icon {
  width: 3.2vh;  height: 3.2vh;  color: #94a3b8;
  transition: all 0.3s ease;
}

.placeholder-text {
  color: #475569;
  font-size: 1.4vh;
  font-weight: 600;
  margin: 0;
}

.placeholder-hint {
  color: #94a3b8;
  font-size: 1.2vh;
  font-weight: 400;
  margin: 0;
}

/* 可折叠内容区域 */
.collapsible-content {
  flex: 1;
  overflow: hidden;
  transition: all 0.5s cubic-bezier(0.4, 0, 0.2, 1);
  max-height: 1000px; /* 足够大的值 */
  opacity: 1;
  transform: scaleY(1);
  transform-origin: top;
}

.collapsible-content.collapsed {
  max-height: 0;
  opacity: 0;
  padding: 0;
  margin: 0;
  transform: scaleY(0);
  transform-origin: top;
  flex: 0; /* 折叠时不占用flex空间 */
}

/* 折叠状态下的卡片特殊处理 */
.shot-card.collapsed {
  min-height: 30vh;
}

.shot-card.collapsed .collapsible-content {
  display: none; /* 完全隐藏折叠内容 */
}

/* 镜头详细信息 */
.shot-details {
  padding: 1vh 1.5vh;
  display: flex;
  flex-direction: column;
  gap: 0.5vh;
}

.detail-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0.3vh 0;
}

.detail-label {
  font-size: 1.3vh;
  color: #6c757d;
  font-weight: 500;
}

.detail-value {
  font-size: 1.3vh;
  color: #495057;
  font-weight: 400;
}

.detail-value.no-content {
  color: #9ca3af;
  font-style: italic;
}

/* 内容区域 */
.shot-content {
  padding: 1vh 1.5vh;
  display: flex;
  flex-direction: column;
  gap: 1vh;
}

.content-section {
  display: flex;
  flex-direction: column;
  gap: 0.5vh;
}

.content-label {
  font-size: 1.3vh;
  color: #6c757d;
  font-weight: 500;
}

.content-box {
  border: 1px solid #e9ecef;
  border-radius: 0.6vh;  padding: 0.8vh;
  background: #f8f9fa;
  min-height: 4vh;
  display: flex;
  align-items: center;
}

.content-text {
  font-size: 1.3vh;
  color: #495057;
  line-height: 1.4;
  word-wrap: break-word;
}

.no-content {
  font-size: 1.3vh;
  color: #adb5bd;
  font-style: italic;
}

.remark-text {
  font-size: 1.2vh;
  color: #6c757d;
  line-height: 1.3;
  word-wrap: break-word;
}

/* 镜头底部 - 确保始终在底部 */
.shot-footer {
  padding: 1.2vh 1.5vh;
  border-top: 1px solid #e5e7eb;
  background: linear-gradient(135deg, #f8fafc, #f1f5f9);
  display: flex;
  align-items: center;
  justify-content: center;
  margin-top: auto;  flex-shrink: 0; /* 防止收缩 */
}

.collapse-button {
  background: linear-gradient(135deg, #ffffff, #f8fafc);
  border: 1px solid #e5e7eb;
  cursor: pointer;
  padding: 0.8vh 1.5vh;
  border-radius: 0.8vh;  transition: all 0.3s ease;
  display: flex;
  align-items: center;
  gap: 0.6vh;
  color: #6b7280;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
}

.collapse-button:hover {
  background: linear-gradient(135deg, #8b5cf6, #7c3aed);
  color: white;
  border-color: #8b5cf6;
  transform: translateY(-1px);
  box-shadow: 0 4px 12px rgba(139, 92, 246, 0.3);
}

.collapse-text {
  font-size: 1.2vh;
  font-weight: 500;
}

.collapse-icon {
  width: 1.6vh;  height: 1.6vh;  transition: transform 0.4s cubic-bezier(0.4, 0, 0.2, 1);
}

.collapse-icon.rotated {
  transform: rotate(180deg);
}

/* 响应式设计 */
@media (max-width: 1200px) {
  .shots-grid {
    grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
    gap: 1.5vh;
  }

  .shot-card {
    min-height: 40vh;
  }

  .shot-card.collapsed {
    min-height: 25vh;
  }

  .shot-image-container {
    width: calc(100% - 1.6vh);
    margin: 0.8vh auto;
    aspect-ratio: 16/9;
    flex-shrink: 0;
  }
}

@media (max-width: 768px) {
  .preview_content {
    padding: 1vh;
  }

  .shots-grid {
    grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
    gap: 1vh;
  }

  .shot-card {
    min-height: 35vh;
  }

  .shot-card.collapsed {
    min-height: 22vh;
  }

  .shot-image-container {
    width: calc(100% - 1.2vh);
    margin: 0 auto;
    margin-top: 0.6vh;
    margin-bottom: 0.6vh;
    aspect-ratio: 16/9;
    flex-shrink: 0;
  }

  .shot-header {
    padding: 1vh;
  }

  .shot-tags {
    padding: 0 1vh 0.8vh 1vh;
  }

  .shot-details,
  .shot-content {
    padding: 0.8vh 1vh;
  }

  .shot-footer {
    padding: 0.8vh 1vh;
  }

  .tag {
    font-size: 1.1vh;
    padding: 0.2vh 0.6vh;
  }

  .detail-label,
  .detail-value,
  .content-label {
    font-size: 1.2vh;
  }

  .content-text,
  .no-content {
    font-size: 1.2vh;
  }

  .shot-title {
    font-size: 1.4vh;
  }

  .collapse-text {
    font-size: 1.1vh;
  }

  .placeholder-text {
    font-size: 1.2vh;
  }
}

/* 超小屏幕优化 */
@media (max-width: 480px) {
  .shots-grid {
    grid-template-columns: 1fr; /* 单列布局 */
    gap: 1vh;
  }

  .shot-card {
    min-height: 30vh;
  }

  .shot-card.collapsed {
    min-height: 18vh;
  }

  .shot-image-container {
    width: calc(100% - 1vh);
    margin: 0.5vh auto;
  }

  .shot-header {
    padding: 0.8vh;
  }

  .shot-tags {
    padding: 0 0.8vh 0.6vh 0.8vh;
  }

  .shot-details,
  .shot-content {
    padding: 0.6vh 0.8vh;
  }

  .shot-footer {
    padding: 0.6vh 0.8vh;
  }

  .tag {
    font-size: 1vh;
    padding: 0.1vh 0.4vh;
  }

  .shot-title {
    font-size: 1.3vh;
  }

  .detail-label,
  .detail-value,
  .content-label {
    font-size: 1.1vh;
  }

  .content-text,
  .no-content {
    font-size: 1.1vh;
  }

  .collapse-text {
    font-size: 1vh;
  }

  .placeholder-text {
    font-size: 1.1vh;
  }
}
</style>
