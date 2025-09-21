<script setup lang="ts">
import {ref, watch, onMounted, computed, onUnmounted} from 'vue'
import {useRouter} from 'vue-router'
import {EditPen, MoreFilled, Clock, Location, Delete, ArrowDown} from '@element-plus/icons-vue'
import {getProjectPlans, createProjectPlan, updateProjectPlan, deleteProjectPlan, getPlanLenses, type ShootingPlanDTO, type CreatePlanRequest, type LensDTO} from '@/api/plans'
import {ElMessage, ElMessageBox} from 'element-plus'
import {useRoute} from 'vue-router'
import {useProjectsStore} from '@/stores/projects'
import {useUserStore} from '@/stores/user'
import {usePlanSelection} from '@/composables/usePlanSelection'
import { logPlanUpdate } from '@/utils/transactionLogger'

const router = useRouter()
const route = useRoute()

// 使用stores和composables
const projectsStore = useProjectsStore()
const userStore = useUserStore()
const { saveSelectedPlan } = usePlanSelection()

type Lens = {
  id?: number
  lensNo: string
  title: string
  env: string
  thumb: string
  checked?: boolean
}

type PlanCard = {
  id: number
  title: string                    // 拍摄场次或拍摄名称
  count: number                    // 此个拍摄计划中总镜头数
  // 拆成三个部分： 日期 时间 室内/外（另加时段，便于展示）
  date: string                     // 例：2025-08-02
  time: string                     // 例：15:13
  timePeriod: string               // 例：Daytime
  inOrOut: 'Indoor' | 'Outdoors'   // 例：Outdoors
  location: string                 // 拍摄地点
  lenses: Lens[]                   // 镜头列表
  checked?: boolean
}

// 格式化日期时间显示
const formatDateTime = (date: string, time: string) => {
  if (!date && !time) return ''

  let result = ''

  // 格式化日期
  if (date) {
    try {
      const dateObj = new Date(date)
      if (!isNaN(dateObj.getTime())) {
        result += dateObj.toLocaleDateString('en-US', {
          month: 'short',
          day: 'numeric',
          year: 'numeric'
        })
      }
    } catch (e) {
      // 如果日期格式不正确，直接显示原始值
      result += date
    }
  }

  // 格式化时间
  if (time) {
    try {
      // 处理时间格式，可能是 "HH:mm" 或 "HH:mm:ss"
      const timeStr = time.includes(':') ? time.split(':').slice(0, 2).join(':') : time
      const timeObj = new Date(`2000-01-01T${timeStr}`)
      if (!isNaN(timeObj.getTime())) {
        const formattedTime = timeObj.toLocaleTimeString('en-US', {
          hour: 'numeric',
          minute: '2-digit',
          hour12: true
        })
        if (result) {
          result += ` at ${formattedTime}`
        } else {
          result = formattedTime
        }
      }
    } catch (e) {
      // 如果时间格式不正确，直接显示原始值
      if (result) {
        result += ` at ${time}`
      } else {
        result = time
      }
    }
  }

  return result
}

// 获取当前项目ID
const currentProjectId = computed(() => {
  return route.query.projectId ? parseInt(route.query.projectId as string) : null
})

// 当前选中的项目
const selectedProject = ref<any>(null)

// 项目下拉菜单相关
const projectDropdownVisible = ref(false)
const storyboardProjects = computed(() => {
  return projectsStore.projects.filter(project => project.type === 'Storyboard')
})

// 处理项目选择事件
const handleProjectSelect = (event: CustomEvent) => {
  const { project } = event.detail
  console.log('Shooting plan project selected:', project)

  selectedProject.value = project

  // 保存项目选择到sessionStorage
  saveSelectedProject(project)

  // 如果有项目ID，重新获取拍摄计划
  if (project?.id) {
    fetchPlans()
  }

  // 只通知侧边栏更新选中状态，不发送project:data:selected事件避免循环
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent('sidebar:project:selected', {
      detail: { project: project }
    }))
  }
}

// 手动选择项目
const selectProject = (project: any) => {
  selectedProject.value = project
  projectDropdownVisible.value = false

  // 重置成功消息标志
  hasShownSuccessMessage.value = false

  // 保存项目选择到sessionStorage
  saveSelectedProject(project)

  // 通知侧边栏更新选中状态
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent('sidebar:project:selected', {
      detail: { project: project }
    }))
  }

  // 获取拍摄计划（这会显示成功消息）
  fetchPlans()
}

// 保存项目选择到sessionStorage
const saveSelectedProject = (project: any) => {
  try {
    sessionStorage.setItem('shooting_plan_selected_project', JSON.stringify(project))
  } catch (error) {
    console.error('Failed to save project selection:', error)
  }
}

// 从sessionStorage恢复项目选择
const restoreSelectedProject = () => {
  try {
    const savedProject = sessionStorage.getItem('shooting_plan_selected_project')
    if (savedProject) {
      const project = JSON.parse(savedProject)
      // 验证项目是否仍然存在于当前项目列表中
      const existsInList = storyboardProjects.value.some(p => p.id === project.id)
      if (existsInList) {
        selectedProject.value = project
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

// 拍摄计划数据
const plans = ref<PlanCard[]>([])
const loading = ref(false)
const hasShownSuccessMessage = ref(false)

// 获取拍摄计划数据
const fetchPlans = async () => {
  const projectId = selectedProject.value?.id || currentProjectId.value
  if (!projectId) {
    // 如果没有项目ID，不显示警告，只是静默返回
    console.log('No project ID available, skipping fetchPlans')
    return
  }

  loading.value = true
  try {
    const response = await getProjectPlans(projectId)
    if (response.code === 200 && response.data) {
      // 先创建计划数组
      plans.value = response.data.map(plan => ({
        id: plan.id,
        title: plan.scenes_title,
        count: plan.lenses_count,
        date: plan.shooting_date || '',
        time: plan.shooting_time || '',
        timePeriod: plan.time_period,
        inOrOut: plan.interior_or_exterior as 'Indoor' | 'Outdoors',
        location: plan.shooting_location || '',
        lenses: [],
        checked: false
      }))

      // 然后为每个计划加载镜头数据
      await Promise.all(plans.value.map(async (plan) => {
        try {
          const lensResponse = await getPlanLenses(plan.id)
          if (lensResponse.code === 200 && lensResponse.data) {
            plan.lenses = lensResponse.data.map(lens => ({
              id: lens.id,
              lensNo: lens.lens_no,
              title: lens.content || `Lens ${lens.lens_no}`,
              env: lens.scenery || 'MS',
              thumb: lens.storyboard_image || lens.reference_image || '',
              checked: loadLensSelection(plan.id, lens.id)
            }))
          }
        } catch (error) {
          console.error(`Failed to fetch lenses for plan ${plan.id}:`, error)
        }
      }))
      // 只在有项目选中且有计划数据且未显示过成功消息时显示加载结果消息
      if (selectedProject.value && plans.value.length > 0 && !hasShownSuccessMessage.value) {
        ElMessage.success(`Successfully loaded ${plans.value.length} ${plans.value.length === 1 ? 'shooting plan' : 'shooting plans'}`)
        hasShownSuccessMessage.value = true
      }
    } else {
      ElMessage.error('Failed to fetch shooting plans')
    }
  } catch (error) {
    console.error('Failed to fetch shooting plans:', error)
    ElMessage.error('Failed to fetch shooting plans')
  } finally {
    loading.value = false
  }
}

// 创建新拍摄计划的表单数据
const newPlanForm = ref({
  scenes_title: '',
  time_period: 'Morning',
  interior_or_exterior: 'interior',
  shooting_date: '',
  shooting_time: '',
  shooting_location: ''
})

// 时段选项
const timePeriodOptions = [
  { label: 'Night', value: 'Night' },
  { label: 'Sunrise', value: 'Sunrise' },
  { label: 'Morning', value: 'Morning' },
  { label: 'Noon', value: 'Noon' },
  { label: 'Afternoon', value: 'Afternoon' },
  { label: 'Evening', value: 'Evening' },
  { label: 'Dusk', value: 'Dusk' },
  { label: 'Sunset', value: 'Sunset' }
]

// 内外景选项
const interiorExteriorOptions = [
  { label: 'Interior', value: 'interior' },
  { label: 'Exterior', value: 'exterior' }
]

// 创建新拍摄计划弹窗
const createNewPlanDialogVisible = ref(false)

// 编辑拍摄计划弹窗
const editPlanDialogVisible = ref(false)
const editingPlan = ref<PlanCard | null>(null)
const editPlanForm = ref({
  scenes_title: '',
  time_period: 'Morning',
  interior_or_exterior: 'interior',
  shooting_date: '',
  shooting_time: '',
  shooting_location: ''
})

const openCreatePlanDialog = () => {
  if (!selectedProject.value) {
    ElMessage.warning('Please select a project first')
    return
  }

  // 重置表单
  newPlanForm.value = {
    scenes_title: '',
    time_period: 'Morning',
    interior_or_exterior: 'interior',
    shooting_date: '',
    shooting_time: '',
    shooting_location: ''
  }

  createNewPlanDialogVisible.value = true
}

// 创建新拍摄计划
const createNewPlan = async () => {
  if (!newPlanForm.value.scenes_title.trim()) {
    ElMessage.warning('Please fill in the scene title')
    return
  }

  try {
    const planData: CreatePlanRequest = {
      scenes_title: newPlanForm.value.scenes_title.trim(),
      time_period: newPlanForm.value.time_period,
      interior_or_exterior: newPlanForm.value.interior_or_exterior,
      shooting_date: newPlanForm.value.shooting_date || undefined,
      shooting_time: newPlanForm.value.shooting_time || undefined,
      shooting_location: newPlanForm.value.shooting_location.trim() || undefined
    }

    const response = await createProjectPlan(selectedProject.value.id, planData)
    if (response.code === 201) {
      ElMessage.success('Shooting plan created successfully')
      createNewPlanDialogVisible.value = false
      // 重新获取拍摄计划列表
      await fetchPlans()
    } else {
      ElMessage.error(response.message || 'Failed to create shooting plan')
    }
  } catch (error) {
    console.error('Failed to create shooting plan:', error)
    ElMessage.error('Failed to create shooting plan')
  }
}

// 编辑拍摄计划
const openEditPlanDialog = (plan: PlanCard) => {
  editingPlan.value = plan
  editPlanForm.value = {
    scenes_title: plan.title,
    time_period: plan.timePeriod,
    interior_or_exterior: plan.inOrOut === 'Indoor' ? 'interior' : 'exterior',
    shooting_date: plan.date,
    shooting_time: plan.time,
    shooting_location: plan.location
  }
  editPlanDialogVisible.value = true
}

const updatePlan = async () => {
  if (!editingPlan.value || !selectedProject.value) return

  try {
    const updateData: CreatePlanRequest = {
      scenes_title: editPlanForm.value.scenes_title,
      time_period: editPlanForm.value.time_period,
      interior_or_exterior: editPlanForm.value.interior_or_exterior,
      shooting_date: editPlanForm.value.shooting_date,
      shooting_time: editPlanForm.value.shooting_time,
      shooting_location: editPlanForm.value.shooting_location
    }

    const response = await updateProjectPlan(selectedProject.value.id, editingPlan.value.id, updateData)
    if (response.code === 200) {
      ElMessage.success('Shooting plan updated successfully!')

      // 记录操作日志
      await logPlanUpdate(editPlanForm.value.scenes_title, editingPlan.value.id)

      // 保存planId用于发送事件
      const updatedPlanId = editingPlan.value.id

      editPlanDialogVisible.value = false
      editingPlan.value = null
      // 重新获取拍摄计划列表
      await fetchPlans()

      // 发送事件通知其他页面更新plan数据
      if (typeof window !== 'undefined') {
        console.log('Shooting Plan: Sending plan:updated event', {
          planId: updatedPlanId,
          updatedPlan: response.data
        })

        // 使用setTimeout确保事件在下一个事件循环中发送
        setTimeout(() => {
          console.log('Shooting Plan: About to dispatch event to window')
          window.dispatchEvent(new CustomEvent('plan:updated', {
            detail: {
              planId: updatedPlanId,
              updatedPlan: response.data
            }
          }))
          console.log('Shooting Plan: Event dispatched after timeout')

          // 再次尝试发送事件，确保被接收
          setTimeout(() => {
            console.log('Shooting Plan: Second attempt to dispatch event')
            window.dispatchEvent(new CustomEvent('plan:updated', {
              detail: {
                planId: updatedPlanId,
                updatedPlan: response.data
              }
            }))
          }, 1000)

          // 第三次尝试发送事件，确保被接收
          setTimeout(() => {
            console.log('Shooting Plan: Third attempt to dispatch event')
            window.dispatchEvent(new CustomEvent('plan:updated', {
              detail: {
                planId: updatedPlanId,
                updatedPlan: response.data
              }
            }))
          }, 2000)
        }, 500)
      }
    } else {
      ElMessage.error(response.message || 'Failed to update shooting plan')
    }
  } catch (error) {
    console.error('Failed to update shooting plan:', error)
    ElMessage.error('Failed to update shooting plan')
  }
}

// 删除拍摄计划
const deletePlan = async (plan: PlanCard) => {
  try {
    await ElMessageBox.confirm(
      `Are you sure you want to delete the shooting plan "${plan.title}"?`,
      'Delete Confirmation',
      {
        confirmButtonText: 'Delete',
        cancelButtonText: 'Cancel',
        type: 'warning',
        confirmButtonClass: 'el-button--danger'
      }
    )

    if (!selectedProject.value) return

    const response = await deleteProjectPlan(selectedProject.value.id, plan.id)
    if (response.code === 200) {
      ElMessage.success('Shooting plan deleted successfully!')
      // 重新获取拍摄计划列表
      await fetchPlans()
    } else {
      ElMessage.error(response.message || 'Failed to delete shooting plan')
    }
  } catch (error) {
    if (error !== 'cancel') {
      console.error('Failed to delete shooting plan:', error)
      ElMessage.error('Failed to delete shooting plan')
    }
  }
}

// 处理计划操作
const handlePlanAction = (command: { action: string; plan: PlanCard }) => {
  if (command.action === 'edit') {
    openEditPlanDialog(command.plan)
  } else if (command.action === 'delete') {
    deletePlan(command.plan)
  }
}

// 导出功能 - 跳转到Export页面
const exportPlans = () => {
  if (!selectedProject.value) {
    ElMessage.warning('Please select a project first')
    return
  }

  if (plans.value.length === 0) {
    ElMessage.warning('No shooting plans available for export in current project')
    return
  }

  // 跳转到Export页面，传递拍摄计划相关参数
  router.push({
    path: '/export',
    query: {
      type: 'shooting_plan',
      projectId: selectedProject.value.id.toString(),
      projectName: selectedProject.value.title
    }
  })
}

// 选择拍摄计划
const selectPlan = (plan: PlanCard) => {
  // 清除其他计划的选择状态
  plans.value.forEach(p => p.checked = false)
  // 选择当前计划
  plan.checked = true

  // 保存plan选择
  saveSelectedPlan(plan)
}

// 跳转到Storyboard Production页面
const goToStoryboardProduction = (plan: PlanCard) => {
  // 先选择计划
  selectPlan(plan)

  // 然后跳转到Storyboard Production页面
  router.push({
    path: '/project',
    query: {
      tab: 'board',
      planId: plan.id.toString()
    }
  })
}

// 保存 lens 选中状态到 localStorage
const saveLensSelection = (planId: number, lensId: number, checked: boolean) => {
  const key = `lens_selection_${planId}_${lensId}`
  if (checked) {
    localStorage.setItem(key, 'true')
  } else {
    localStorage.removeItem(key)
  }
}

// 从 localStorage 加载 lens 选中状态
const loadLensSelection = (planId: number, lensId: number): boolean => {
  const key = `lens_selection_${planId}_${lensId}`
  return localStorage.getItem(key) === 'true'
}

// 选择/取消选择整个 plan
const togglePlanCheck = (p: PlanCard) => {
  if (p.checked) {
    // 如果已选中，则取消选择
    p.checked = false
  } else {
    // 如果未选中，则选择计划（不跳转）
    selectPlan(p)
  }
}

// 选择/取消选择单个 lens
const toggleCheck = (p: PlanCard, lens: Lens) => {
  if (lens.checked) {
    // 如果已选中，则取消选择
    lens.checked = false
    saveLensSelection(p.id, lens.id || 0, false)
  } else {
    // 如果未选中，则选择当前 lens
    lens.checked = true
    saveLensSelection(p.id, lens.id || 0, true)
  }
}

// 计算属性：按钮是否应该禁用
const isNewPlanDisabled = computed(() => !selectedProject.value)
const isExportDisabled = computed(() => !selectedProject.value || plans.value.length === 0)

onMounted(async () => {
  // 监听项目选择事件
  if (typeof window !== 'undefined') {
    window.addEventListener('project:data:selected', handleProjectSelect as EventListener)
  }

  // 加载用户的项目列表
  const userId = userStore.getCurrentUserId()
  if (userId) {
    await projectsStore.fetchByUser(userId)

    // 优先使用URL中的项目ID，如果没有则尝试恢复之前选择的项目
    const projectId = currentProjectId.value
    
    if (projectId) {
      // 优先使用URL中的项目ID
      const project = storyboardProjects.value.find(p => p.id === projectId)
      if (project) {
        selectedProject.value = project
        saveSelectedProject(project)
        await fetchPlans()

        // 通知侧边栏更新选中状态
        if (typeof window !== 'undefined') {
          window.dispatchEvent(new CustomEvent('sidebar:project:selected', {
            detail: { project: project }
          }))
        }
      }
    } else {
      // 如果没有URL中的项目ID，则尝试恢复之前选择的项目
      const restored = restoreSelectedProject()
      if (restored) {
        await fetchPlans()

        // 通知侧边栏更新选中状态
        if (typeof window !== 'undefined' && selectedProject.value) {
          window.dispatchEvent(new CustomEvent('sidebar:project:selected', {
            detail: { project: selectedProject.value }
          }))
        }
      }
    }
  }
})

// 监听项目列表变化，尝试恢复项目选择
watch(() => projectsStore.projects, (newProjects) => {
  if (newProjects.length > 0 && !selectedProject.value) {
    console.log('[Shooting Plan] Projects loaded, attempting to restore selection...')

    // 检查是否有来自其他页面的项目选择事件
    const hasRecentProjectSelection = sessionStorage.getItem('recent_project_selection')
    if (hasRecentProjectSelection) {
      console.log('[Shooting Plan] Recent project selection detected, skipping auto-restore')
      sessionStorage.removeItem('recent_project_selection')
      return
    }

    // 优先使用URL中的项目ID
    const projectId = currentProjectId.value
    if (projectId) {
      const project = storyboardProjects.value.find(p => p.id === projectId)
      if (project) {
        selectedProject.value = project
        saveSelectedProject(project)
        fetchPlans()

        // 通知侧边栏更新选中状态
        if (typeof window !== 'undefined') {
          window.dispatchEvent(new CustomEvent('sidebar:project:selected', {
            detail: { project: project }
          }))
        }
        return
      }
    }

    // 如果没有URL中的项目ID，则尝试恢复之前选择的项目
    const restored = restoreSelectedProject()
    if (restored) {
      fetchPlans()

      // 通知侧边栏更新选中状态
      if (typeof window !== 'undefined' && selectedProject.value) {
        window.dispatchEvent(new CustomEvent('sidebar:project:selected', {
          detail: { project: selectedProject.value }
        }))
      }
    }
  }
}, { deep: true })

onUnmounted(() => {
  // 清理事件监听
  if (typeof window !== 'undefined') {
    window.removeEventListener('project:data:selected', handleProjectSelect as EventListener)
  }
})
</script>

<template>
  <div class="card_head">
    <div class="card_head_left">
      <b class="content_title" style="font-size: 23px">Create Plans</b>
      <el-popover
          class="box-item"
          title="About Creating Plans"
          content="In this section, you can create shooting plans by setting the scene, time, and location. Each plan will gather the related shots together, helping you organize your storyboard more clearly."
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

      <div class="plan_name" v-if="selectedProject">
        <span style="color: #409EFF; font-weight: bold;">Current: {{ selectedProject.title }}</span>
      </div>
    </div>

    <div class="card_head_right">
      <el-button type="primary" plain class="custom-pink-button"
                  :disabled="isNewPlanDisabled" @click="openCreatePlanDialog">
          <span class="qa_icon" aria-hidden="true">
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="currentColor"
                 class="button_icon button_icon">
              <path
                  d="M8.75 3.75a.75.75 0 0 0-1.5 0v3.5h-3.5a.75.75 0 0 0 0 1.5h3.5v3.5a.75.75 0 0 0 1.5 0v-3.5h3.5a.75.75 0 0 0 0-1.5h-3.5v-3.5Z"/>
            </svg>
          </span>
          New Plan
        </el-button>

      <!-- Select Project 下拉菜单 -->
      <el-dropdown trigger="click" @command="selectProject">
        <el-button type="primary" plain class="custom-blue-button">
          <span class="qa_icon" aria-hidden="true">
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20" fill="currentColor" class="button_icon">
              <path fill-rule="evenodd" d="M15.988 3.012A2.25 2.25 0 0 1 18 5.25v6.5A2.25 2.25 0 0 1 15.75 14H13.5V7A2.5 2.5 0 0 0 11 4.5H8.128a2.252 2.252 0 0 1 1.884-1.488A2.25 2.25 0 0 1 12.25 1h1.5a2.25 2.25 0 0 1 2.238 2.012ZM11.5 3.25a.75.75 0 0 1 .75-.75h1.5a.75.75 0 0 1 .75.75v.25h-3v-.25Z" clip-rule="evenodd" />
              <path fill-rule="evenodd" d="M2 7a1 1 0 0 1 1-1h8a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1V7Zm2 3.25a.75.75 0 0 1 .75-.75h4.5a.75.75 0 0 1 0 1.5h-4.5a.75.75 0 0 1-.75-.75Zm0 3.5a.75.75 0 0 1 .75-.75h4.5a.75.75 0 0 1 0 1.5h-4.5a.75.75 0 0 1-.75-.75Z" clip-rule="evenodd" />
            </svg>
          </span>
          Select Project
          <el-icon class="el-icon--right"><ArrowDown /></el-icon>
        </el-button>

        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item
              v-for="project in storyboardProjects"
              :key="project.id"
              :command="project"
              :disabled="selectedProject?.id === project.id"
            >
              <div class="project-item">
                <span class="project-title">{{ project.title }}</span>
                <span class="project-type">{{ project.type }}</span>
              </div>
            </el-dropdown-item>
            <el-dropdown-item v-if="storyboardProjects.length === 0" disabled>
              No Storyboard projects available
            </el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>

      <el-button type="primary" plain class="custom-yellow-button" :disabled="isExportDisabled" @click="exportPlans">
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
      <p class="loading-text">Loading shooting plans...</p>
    </div>
  </div>

  <!-- 拍摄计划列表 -->
  <div v-else-if="plans.length > 0" class="plans-container">
    <el-card v-for="(p, pIndex) in plans" :key="p.id" class="plan-card" shadow="hover" @click="togglePlanCheck(p)">
        <!-- 卡片内容 -->
        <div class="card-main">
          <div class="card-header">
            <div class="title">
              <span class="plan-title">{{ p.title }}</span>
              <span class="plan-count">{{ p.count }}</span>
            </div>
            <div class="actions">
              <el-dropdown trigger="click" @command="handlePlanAction">
                <el-button text circle :icon="MoreFilled" aria-label="More operations"/>
                <template #dropdown>
                  <el-dropdown-menu>
                    <el-dropdown-item :command="{ action: 'edit', plan: p }">
                      <el-button text circle :icon="EditPen" aria-label="Edit the plan"/>
                      Modify
                    </el-dropdown-item>
                    <el-dropdown-item divided :command="{ action: 'delete', plan: p }">
                      <el-button text circle :icon="Delete" aria-label="Delete the plan"/>
                      Delete
                    </el-dropdown-item>
                  </el-dropdown-menu>
                </template>
              </el-dropdown>
            </div>
          </div>

          <!-- 时间与地点信息 -->
          <div class="meta-row">
            <span class="meta">
              <el-icon><Clock/></el-icon>
              <span v-if="p.date || p.time">
                {{ formatDateTime(p.date, p.time) }} • {{ p.timePeriod }} • {{ p.inOrOut }}
              </span>
              <span v-else>
                {{ p.timePeriod }} • {{ p.inOrOut }}
              </span>
            </span>
            <span class="meta">
              <el-icon><Location/></el-icon>
              {{ p.location || 'No location specified' }}
            </span>
          </div>

          <!-- 镜头预览或空状态 -->
          <div v-if="p.lenses && p.lenses.length > 0" class="lens-preview" @click.stop="goToStoryboardProduction(p)">
            <div v-for="(lens, idx) in p.lenses" :key="idx" class="lens-pill">
              <!-- 圆形选择点 -->
              <button
                class="pill-check"
                :aria-pressed="!!lens.checked"
                @click.stop="toggleCheck(p, lens)"
                aria-label="Select the lens"
                type="button"
              >
                <!-- 选中时显示 SVG 图标 -->
                <svg v-if="lens.checked" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20" fill="currentColor" class="size-5">
                  <path fill-rule="evenodd" d="M10 18a8 8 0 1 0 0-16 8 8 0 0 0 0 16Zm3.857-9.809a.75.75 0 0 0-1.214-.882l-3.483 4.79-1.88-1.88a.75.75 0 1 0-1.06 1.061l2.5 2.5a.75.75 0 0 0 1.137-.089l4-5.5Z" clip-rule="evenodd" />
                </svg>
                <!-- 未选中时显示圆点 -->
                <span v-else class="dot"></span>
              </button>

              <!-- 缩略图 -->
              <img class="pill-thumb" :src="lens.thumb" alt="lens thumbnail"/>

              <!-- 右侧信息 -->
              <div class="pill-info">
                <div class="info">
                  <div class="pill-no">{{ lens.lensNo }}</div>
                  <div class="pill-title">{{ lens.title }}</div>
                </div>
                <div class="pill-env">{{ lens.env }}</div>
              </div>
            </div>
          </div>

          <!-- 空状态 -->
          <div v-else class="empty-lens-state" @click.stop="goToStoryboardProduction(p)">
            <el-empty description="No shots created yet" />
          </div>
        </div>
      </el-card>
    </div>

    <!-- 空状态提示 -->
    <div v-else class="empty-state">
      <div class="empty-content">
        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor" class="empty-icon">
          <path fill-rule="evenodd" d="M12 2.25c-5.385 0-9.75 4.365-9.75 9.75s4.365 9.75 9.75 9.75 9.75-4.365 9.75-9.75S17.385 2.25 12 2.25ZM12 18a6 6 0 1 1 0-12 6 6 0 0 1 0 12Z" clip-rule="evenodd" />
          <path d="M12 8.25a.75.75 0 0 1 .75.75v3.75a.75.75 0 0 1-1.5 0V9a.75.75 0 0 1 .75-.75ZM12 15a.75.75 0 1 0 0-1.5.75.75 0 0 0 0 1.5Z" />
        </svg>
        <h3 class="empty-title">No shooting plans yet</h3>
        <p class="empty-description">Click "New Plan" button to create your first shooting plan.</p>
      </div>
    </div>

  <!-- 创建新拍摄计划弹窗 -->
  <el-dialog
    v-model="createNewPlanDialogVisible"
    title="Create New Shooting Plan"
    width="70vh"
    :close-on-click-modal="false"
    :close-on-press-escape="false"
    class="plan-dialog"
  >
    <el-form :model="newPlanForm" label-width="140px" label-position="left" class="plan-form">
      <el-form-item label="Scene Title" required>
        <el-input
          v-model="newPlanForm.scenes_title"
          placeholder="Enter scene title or name"
          maxlength="100"
          show-word-limit
        />
        <div class="field-hint">Brief description of the scene or shot sequence</div>
      </el-form-item>

      <el-row :gutter="20">
        <el-col :span="12">
          <el-form-item label="Time Period">
            <el-select
              v-model="newPlanForm.time_period"
              placeholder="Select time period"
              style="width: 100%"
            >
              <el-option
                v-for="option in timePeriodOptions"
                :key="option.value"
                :label="option.label"
                :value="option.value"
              />
            </el-select>
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="Interior/Exterior">
            <el-select
              v-model="newPlanForm.interior_or_exterior"
              placeholder="Select location type"
              style="width: 100%"
            >
              <el-option
                v-for="option in interiorExteriorOptions"
                :key="option.value"
                :label="option.label"
                :value="option.value"
              />
            </el-select>
          </el-form-item>
        </el-col>
      </el-row>

      <el-row :gutter="20">
        <el-col :span="12">
          <el-form-item label="Shooting Date" required>
            <el-date-picker
              v-model="newPlanForm.shooting_date"
              type="date"
              placeholder="Select shooting date"
              style="width: 100%"
              format="YYYY-MM-DD"
              value-format="YYYY-MM-DD"
            />
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="Shooting Time" required>
            <el-time-picker
              v-model="newPlanForm.shooting_time"
              placeholder="Select shooting time"
              style="width: 100%"
              format="HH:mm"
              value-format="HH:mm"
            />
          </el-form-item>
        </el-col>
      </el-row>

      <el-form-item label="Shooting Location">
        <el-input
          v-model="newPlanForm.shooting_location"
          placeholder="Enter shooting location"
          maxlength="100"
          show-word-limit
        />
        <div class="field-hint">Specific address or location name</div>
      </el-form-item>
    </el-form>

    <template #footer>
      <div class="dialog-footer">
        <el-button @click="createNewPlanDialogVisible = false">Cancel</el-button>
        <el-button type="primary" @click="createNewPlan">Create</el-button>
      </div>
    </template>
  </el-dialog>

  <!-- 编辑拍摄计划弹窗 -->
  <el-dialog
    v-model="editPlanDialogVisible"
    title="Edit Shooting Plan"
    width="70vh"
    :close-on-click-modal="false"
    :close-on-press-escape="false"
    class="plan-dialog"
  >
    <el-form :model="editPlanForm" label-width="140px" label-position="left" class="plan-form">
      <el-form-item label="Scene Title" required>
        <el-input
          v-model="editPlanForm.scenes_title"
          placeholder="Enter scene title or name"
          maxlength="100"
          show-word-limit
        />
        <div class="field-hint">Brief description of the scene or shot sequence</div>
      </el-form-item>

      <el-row :gutter="20">
        <el-col :span="12">
          <el-form-item label="Time Period">
            <el-select
              v-model="editPlanForm.time_period"
              placeholder="Select time period"
              style="width: 100%"
            >
              <el-option
                v-for="option in timePeriodOptions"
                :key="option.value"
                :label="option.label"
                :value="option.value"
              />
            </el-select>
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="Interior/Exterior">
            <el-select
              v-model="editPlanForm.interior_or_exterior"
              placeholder="Select location type"
              style="width: 100%"
            >
              <el-option
                v-for="option in interiorExteriorOptions"
                :key="option.value"
                :label="option.label"
                :value="option.value"
              />
            </el-select>
          </el-form-item>
        </el-col>
      </el-row>

      <el-row :gutter="20">
        <el-col :span="12">
          <el-form-item label="Shooting Date" required>
            <el-date-picker
              v-model="editPlanForm.shooting_date"
              type="date"
              placeholder="Select shooting date"
              style="width: 100%"
              format="YYYY-MM-DD"
              value-format="YYYY-MM-DD"
            />
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="Shooting Time" required>
            <el-time-picker
              v-model="editPlanForm.shooting_time"
              placeholder="Select shooting time"
              style="width: 100%"
              format="HH:mm"
              value-format="HH:mm"
            />
          </el-form-item>
        </el-col>
      </el-row>

      <el-form-item label="Shooting Location">
        <el-input
          v-model="editPlanForm.shooting_location"
          placeholder="Enter shooting location"
          maxlength="100"
          show-word-limit
        />
        <div class="field-hint">Specific address or location name</div>
      </el-form-item>
    </el-form>

    <template #footer>
      <div class="dialog-footer">
        <el-button @click="editPlanDialogVisible = false">Cancel</el-button>
        <el-button type="primary" @click="updatePlan">Update</el-button>
      </div>
    </template>
  </el-dialog>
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


/* 拍摄计划容器样式 */
.plans-container {
  display: flex;
  flex-direction: row;
  gap: 2vh;
  margin: 2vh;
  overflow-x: auto;
  overflow-y: auto;
  max-height: calc(100vh - 200px);
  padding-bottom: 2vh;
}

/* 为滚动条添加样式 */
.plans-container::-webkit-scrollbar {
  height: 8px;
  width: 8px;
}

.plans-container::-webkit-scrollbar-track {
  background: transparent;
}

.plans-container::-webkit-scrollbar-thumb {
  background: transparent;
  border-radius: 4px;
}

.plans-container::-webkit-scrollbar-thumb:hover {
  background: #a8a8a8;
}

/* 悬停时显示滚动条 */
.plans-container:hover::-webkit-scrollbar-thumb {
  background: #c1c1c1;
}

/* 滚动时显示滚动条 */
.plans-container:focus::-webkit-scrollbar-thumb {
  background: #c1c1c1;
}

/* 空状态样式 */
.empty-state {
  background: white;
  border-radius: 12px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
  border: 1px solid #e0e0e0;
  margin: 2vh;
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 400px;
}

.empty-content {
  text-align: center;
  padding: 4vh;
  max-width: 500px;
}

.empty-icon {
  width: 80px;
  height: 80px;
  color: #f59fc2;
  margin-bottom: 2vh;
}

.empty-title {
  font-size: 24px;
  color: #495057;
  margin-bottom: 1vh;
  font-weight: 600;
}

.empty-description {
  font-size: 16px;
  color: #6c757d;
  line-height: 1.6;
  margin-bottom: 3vh;
}
.plan-card {
  width: 55vh;
  min-width: 55vh;
  min-height: 45vh !important;
  flex-shrink: 0;
  border-radius: 18px;
  --pad: 16px;
  display: block;
}

.plan-card :deep(.el-card__body) {
  padding: 0 var(--pad) var(--pad) var(--pad);
  min-height: calc(45vh - 32px);
  display: flex;
  flex-direction: column;
}

.card-main {
  min-height: calc(45vh - 64px);
  padding-top: 2vh;
  flex: 1;
  display: flex;
  flex-direction: column;
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.title {
  display: flex;
  align-items: baseline;
  gap: 8px;
}

.plan-title {
  font-size: 18px;
  font-weight: 700;
  color: #222;
}
.plan-count {
  font-size: 18px;
  font-weight: 600;
  color: #9aa0a6;
  margin-left: 1vh;
}

.actions :deep(.el-button) {
  margin-left: 4px;
}

.meta-row {
  display: flex;
  flex-direction: column;
  justify-content: center;
  color: #9aa0a6;
  font-size: 13px;
  margin-bottom: 1vh;
}

.meta {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

/* 胶囊样式（Flex 布局） */
.lens-pill {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 16px 18px;
  border-radius: 30px;
  overflow: hidden;
  transition: all 0.2s ease;
  cursor: pointer;
}

.lens-pill:hover {
  background: linear-gradient(90deg, #fef3c7 20%, #f9fbfa 100%);
  box-shadow: 0 2px 8px rgba(64, 158, 255, 0.2);
  transform: translateY(-1px);
}

/* 胶囊内的选择按钮 */
.pill-check {
  border: none;
  background: transparent;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 0;
  outline: none;
  cursor: pointer;
}

.pill-check .dot {
  width: 18px;
  height: 18px;
  border-radius: 999px;
  border: 2px solid #aeb4bd;
  background: #fff;
  transition: all .15s ease;
}

.pill-check .dot.on {
  border-color: #111;
  background: #111;
}

.pill-check svg {
  width: 22px;
  height: 22px;
  color: #111;
}

/* 缩略图 */
.pill-thumb {
  width: 30vh;
  height: 16vh;
  object-fit: cover;
  box-shadow: 0 2px 8px rgba(0, 0, 0, .08);
}

/* 右侧信息区 */
.pill-info {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap:8vh;
  min-width: 0;
}

.pill-no {
  font-size: 13px;
  color: #6b7280;
  font-weight: 600;
}

.pill-title {
  font-size: 16px;
  font-weight: 800;
  color: #3a3d42;
  line-height: 1.2;
  word-break: break-all;
}

.pill-env {
  font-size: 12px;
  color: #7b818b;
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

/* 弹窗样式 */
.plan-dialog {
  height: 92vh !important;
  max-height: 92vh;
  overflow-y: auto;
}

:deep(.plan-dialog .el-dialog) {
  height: 92vh;
  max-height: 92vh;
  display: flex;
  flex-direction: column;
}

:deep(.plan-dialog .el-dialog__body) {
  flex: 1;
  overflow-y: auto;
  padding: 1.5vh 3vh;
}

:deep(.plan-dialog .el-dialog__header) {
  padding: 1.5vh 3vh 0.5vh;
  border-bottom: 1px solid #f0f0f0;
}

:deep(.plan-dialog .el-dialog__footer) {
  padding: 0.5vh 3vh 1.5vh;
  border-top: 1px solid #f0f0f0;
}

.dialog-footer {
  display: flex;
  justify-content: flex-end;
  gap: 1vh;
}

/* 表单样式优化 */
.plan-form {
  padding: 0;
}

:deep(.plan-form .el-form-item__label) {
  font-weight: 600;
  color: #333;
  margin-bottom: 0.5vh;
  font-size: 14px;
  line-height: 1.4;
}

:deep(.plan-form .el-form-item) {
  margin-bottom: 2vh;
}

:deep(.plan-form .el-form-item__content) {
  line-height: 1.4;
}

:deep(.plan-form .el-input__inner) {
  border-radius: 8px;
  height: 3.5vh;
  line-height: 3.5vh;
  border: 1px solid #dcdfe6;
  transition: border-color 0.2s;
}

:deep(.plan-form .el-input__inner:focus) {
  border-color: #409eff;
}

:deep(.plan-form .el-select .el-input__inner) {
  border-radius: 8px;
  height: 3.5vh;
  line-height: 3.5vh;
}

:deep(.plan-form .el-date-editor.el-input) {
  border-radius: 8px;
  height: 3.5vh;
}

:deep(.plan-form .el-time-picker .el-input__inner) {
  border-radius: 8px;
  height: 3.5vh;
  line-height: 3.5vh;
}

/* 空状态样式 */
.empty-lens-state {
  display: flex;
  justify-content: center;
  align-items: center;
  min-height: 120px;
  padding: 20px;
  background-color: #fafafa;
  border-radius: 8px;
  border: 1px dashed #e0e0e0;
  cursor: pointer;
  transition: all 0.2s ease;
}

.empty-lens-state:hover {
  background-color: #f0f0f0;
  border-color: #409eff;
  transform: translateY(-1px);
}

.empty-lens-state :deep(.el-empty) {
  padding: 0;
}

.empty-lens-state :deep(.el-empty__image) {
  margin-bottom: 8px;
}

.empty-lens-state :deep(.el-empty__description) {
  margin-top: 0;
}

/* 镜头预览容器 */
.lens-preview {
  background-color: #fafafa;
  transition: all 0.2s ease;
  border-radius: 10px;
  padding: 1vh;
  max-height: 60vh;
  overflow-y: auto;
  overflow-x: hidden;
  /* 动态高度，根据内容调整 */
  height: auto;
  min-height: auto;
}

/* 自定义滚动条样式 - 只在需要时显示 */
.lens-preview::-webkit-scrollbar {
  width: 6px;
}

.lens-preview::-webkit-scrollbar-track {
  background: transparent;
  border-radius: 3px;
}

.lens-preview::-webkit-scrollbar-thumb {
  background: transparent;
  border-radius: 3px;
  transition: background 0.2s ease;
}

/* 只在悬浮时显示滚动条 */
.lens-preview:hover::-webkit-scrollbar-thumb {
  background: #c1c1c1;
}

.lens-preview:hover::-webkit-scrollbar-thumb:hover {
  background: #a8a8a8;
}

/* 更多镜头提示样式 */
.more-lenses-hint {
  text-align: center;
  padding: 8px 16px;
  margin-top: 8px;
}

.more-text {
  font-size: 12px;
  color: #909399;
  background: #f5f7fa;
  padding: 4px 12px;
  border-radius: 12px;
  border: 1px dashed #d9d9d9;
}

/* 字段提示样式 */
.field-hint {
  font-size: 12px;
  color: #909399;
  margin-top: 0.3vh;
  line-height: 1.3;
}

/* 必填字段标识 */
:deep(.plan-form .el-form-item.is-required .el-form-item__label::before) {
  content: '*';
  color: #f56c6c;
  margin-right: 4px;
}

/* 行间距优化 */
:deep(.plan-form .el-row) {
  margin-bottom: 0;
}

:deep(.plan-form .el-col) {
  padding-left: 10px;
  padding-right: 10px;
}

:deep(.plan-form .el-col:first-child) {
  padding-left: 0;
}

:deep(.plan-form .el-col:last-child) {
  padding-right: 0;
}

/* 响应式设计 */
@media (max-width: 768px) {
  .plans-container {
    flex-direction: column;
    overflow-x: hidden;
    max-height: none;
  }

  .plan-card {
    width: 100%;
    min-width: auto;
  }

  .plan-dialog {
    width: 95vw !important;
    height: 92vh !important;
    max-height: 92vh;
  }

  :deep(.plan-dialog .el-dialog__body) {
    padding: 1vh 2vh;
  }

  :deep(.plan-dialog .el-dialog__header) {
    padding: 1vh 2vh 0.3vh;
  }

  :deep(.plan-dialog .el-dialog__footer) {
    padding: 0.3vh 2vh 1vh;
  }

  :deep(.el-form-item__label) {
    width: 100px !important;
  }

  :deep(.el-form-item) {
    margin-bottom: 1vh;
  }
}
</style>
