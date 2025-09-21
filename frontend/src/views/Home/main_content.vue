<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount, onActivated, computed, nextTick } from 'vue'
import { Search, Upload, Document } from '@element-plus/icons-vue'
import { get, post } from '@/utils/http'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useUserStore } from '@/stores/user'
import { useProjectsStore } from '@/stores/projects'
import { useTemplatesStore } from '@/stores/templates'
import { logProjectCreate, logImport } from '@/utils/transactionLogger'

const router = useRouter()

// 常量配置
const CONFIG = {
  GALLERY_LIMIT: 4,
  API_ENDPOINTS: {
    STATISTICS: '/slens/api/statistics',
    SHOOTING_PLANS: '/slens/api/shooting_plans'
  }
} as const

// 映射常量
const TIME_PERIOD_MAP: Record<string, string> = {
  'Night': 'night',
  'Sunrise': 'sunrise',
  'Morning': 'morning',
  'Noon': 'noon',
  'Afternoon': 'afternoon',
  'Evening': 'nightfall',
  'Dusk': 'dusk',
  'Sunset': 'sunset'
} as const

const LOCATION_MAP: Record<string, string> = {
  'interior': 'interior',
  'exterior': 'exterior'
} as const

// 接口定义
interface ShootingPlan {
  id: number
  scenes_title: string
  time_period: string
  interior_or_exterior: string
  shooting_location: string
  created_at: string
  project_id: number
  lenses_count: number
  first_lens_image?: string
}

interface Statistics {
  projects: number
  shooting_plans: number
  templates: number
  shots: number
}

// 响应式数据
const searchInput = ref('')
const loading = ref(false)
const error = ref<string | null>(null)
const user = ref<any>(null)
const userStore = useUserStore()
const projectsStore = useProjectsStore()
const templatesStore = useTemplatesStore()

// 搜索历史
const searchHistory = ref<string[]>([])
const maxHistoryItems = 5

const stats = ref<Statistics>({
  projects: 0,
  shooting_plans: 0,
  templates: 0,
  shots: 0,
})

// —— 统计数值动画 ——
const anim = ref<Statistics>({
  projects: 0,
  shooting_plans: 0,
  templates: 0,
  shots: 0,
})

// 新建项目对话框相关状态
const createOpen = ref(false)
const creating = ref(false)
const form = ref<{ title: string; type: string; template: string }>({
  title: '',
  type: 'Storyboard',
  template: 'default',
})

// Import Script 对话框相关状态
const importScriptOpen = ref(false)
const importingScript = ref(false)
const scriptForm = ref<{ title: string; content: string }>({
  title: '',
  content: ''
})
const uploadedFile = ref<File | null>(null)

type StatKey = keyof Statistics

const easeOutCubic = (t: number) => 1 - Math.pow(1 - t, 3)

function animateStat(key: StatKey, to: number, duration = 800) {
  const from = anim.value[key] || 0
  const start = performance.now()
  function step(now: number) {
    const p = Math.min(1, (now - start) / duration)
    anim.value[key] = Math.round(from + (to - from) * easeOutCubic(p))
    if (p < 1) requestAnimationFrame(step)
  }
  requestAnimationFrame(step)
}

const shootingPlans = ref<ShootingPlan[]>([])

// 计算属性
const hasShootingPlans = computed(() => shootingPlans.value.length > 0)
const isLoading = computed(() => loading.value)

// 搜索功能
const filteredShootingPlans = computed(() => {
  if (!searchInput.value.trim()) {
    return shootingPlans.value
  }

  const searchTerm = searchInput.value.toLowerCase().trim()
  return shootingPlans.value.filter(plan =>
    plan.scenes_title.toLowerCase().includes(searchTerm) ||
    plan.shooting_location?.toLowerCase().includes(searchTerm) ||
    plan.time_period.toLowerCase().includes(searchTerm) ||
    plan.interior_or_exterior.toLowerCase().includes(searchTerm)
  )
})

const hasFilteredShootingPlans = computed(() => filteredShootingPlans.value.length > 0)

// 搜索处理函数
const handleSearch = (): void => {
  const searchTerm = searchInput.value.trim()

  if (!searchTerm) {
    ElMessage.warning('Please enter search content')
    return
  }

  // Validate data availability
  if (!hasShootingPlans.value) {
    ElMessage.error('No shooting plans data available')
    return
  }

  // Add to search history
  addToSearchHistory(searchTerm)

  // Check search results
  if (!hasFilteredShootingPlans.value) {
    ElMessage.info(`No results found for "${searchTerm}"`)
    return
  }

  // Scroll to first result
  scrollToFirstResult()

  // Show search results notification
  ElMessage.success(`Found ${filteredShootingPlans.value.length} result(s) for "${searchTerm}"`)
}

// Add to search history
const addToSearchHistory = (term: string): void => {
  // Remove duplicates
  const filteredHistory = searchHistory.value.filter(item => item !== term)

  // Add to beginning
  searchHistory.value = [term, ...filteredHistory].slice(0, maxHistoryItems)

  // Save to local storage
  localStorage.setItem('searchHistory', JSON.stringify(searchHistory.value))
}

// Load search history from local storage
const loadSearchHistory = (): void => {
  try {
    const saved = localStorage.getItem('searchHistory')
    if (saved) {
      searchHistory.value = JSON.parse(saved)
    }
  } catch (error) {
    console.warn('Failed to load search history:', error)
  }
}

// Clear search
const handleClearSearch = (): void => {
  searchInput.value = ''
  ElMessage.info('Search cleared')
}

// 滚动到第一个搜索结果
const scrollToFirstResult = (): void => {
  nextTick(() => {
    const galleryElement = document.getElementById('example_gallery')
    if (galleryElement) {
      // 先滚动到 Gallery 区域
      galleryElement.scrollIntoView({
        behavior: 'smooth',
        block: 'start'
      })

      // 然后高亮第一个搜索结果
      setTimeout(() => {
        const firstCard = galleryElement.querySelector('.example_card')
        if (firstCard) {
          firstCard.classList.add('search-highlight')
          setTimeout(() => {
            firstCard.classList.remove('search-highlight')
          }, 2000)
        }
      }, 500)
    }
  })
}

// API调用函数
const fetchStatistics = async (): Promise<void> => {
  try {
    if (!user.value?.id && !user.value?.user_id) {
      console.warn('No user ID available for statistics request')
      console.log('Current user object:', user.value)
      return
    }
    const userId = user.value?.id || user.value?.user_id
    console.log('[SLens] Fetching statistics for user ID:', userId)
    const response = await get(`${CONFIG.API_ENDPOINTS.STATISTICS}?user_id=${userId}`)
    console.log('[SLens] Statistics API response:', response)
    if (response.code === 200) {
      const newStats: Statistics = {
        projects: response.data.projects || 0,
        shooting_plans: response.data.shooting_plans || 0,
        templates: response.data.templates || 0,
        shots: response.data.shots || 0,
      }
      // 存储真实值
      stats.value = newStats
      // 开启动画到目标值
      animateStat('projects', newStats.projects)
      animateStat('shooting_plans', newStats.shooting_plans)
      animateStat('templates', newStats.templates)
      animateStat('shots', newStats.shots)
      console.log('[SLens] Updated stats:', stats.value)
    }
  } catch (err) {
    console.error('Failed to fetch statistics:', err)
    error.value = 'Failed to get statistics.'
    ElMessage.error('Failed to get statistics.')
  }
}

const fetchShootingPlans = async (): Promise<void> => {
  try {
    if (!user.value?.id && !user.value?.user_id) {
      console.warn('No user ID available for shooting plans request')
      return
    }
    const userId = user.value?.id || user.value?.user_id
    const response = await get(`${CONFIG.API_ENDPOINTS.SHOOTING_PLANS}?user_id=${userId}&limit=${CONFIG.GALLERY_LIMIT}`)
    if (response.code === 200) {
      shootingPlans.value = response.data || []
    }
  } catch (err) {
    console.error('Failed to fetch shooting plans:', err)
    error.value = 'Get the shooting plan failed.'
    ElMessage.error('Get the shooting plan failed.')
  }
}

// 工具函数
const formatTime = (timeStr: string): string => {
  if (!timeStr) return ''
  try {
    const date = new Date(timeStr)
    return date.toLocaleString('zh-CN', {
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit'
    })
  } catch {
    return timeStr
  }
}

const getTimePeriodText = (period: string): string => {
  return TIME_PERIOD_MAP[period] || period
}

const getLocationText = (location: string): string => {
  return LOCATION_MAP[location] || location
}

// 事件处理函数
const handlePlanClick = (plan: ShootingPlan): void => {
  router.push({ path: '/project', query: { tab: 'plan', projectId: plan.project_id } })
}

// 新建项目功能
const handleNewProject = (): void => {
  form.value = { title: '', type: 'Storyboard', template: 'default' }
  createOpen.value = true
}

// 提交新建项目
const submitCreate = async () => {
  try {
    if (!user.value) {
      const loaded = userStore.loadUser()
      if (loaded) user.value = loaded
    }
    const userId = user.value?.id ?? user.value?.user_id
    if (!userId) {
      ElMessage.error('Please log in first!')
      await router.replace('/login')
      return
    }

    if (!form.value.title.trim()) {
      ElMessage.error('Please enter the name of the project!')
      return
    }

    creating.value = true
    const payload: any = {
      title: form.value.title.trim(),
      type: form.value.type,
      user_id: userId,
    }

    // 只有当类型是Storyboard时才添加template字段
    if (form.value.type === 'Storyboard') {
      payload.template = form.value.template
    }

    const res = await post('/slens/api/projects', payload)
    if (res && (res.code === 201 || res.code === 200)) {
      ElMessage.success('The project has been created!')
      // 构造一个新项目对象并写入全局 store
      const nowIso = new Date().toISOString()
      const newProject = {
        id: res?.data?.id ?? Date.now(),
        title: payload.title,
        type: payload.type,
        template: payload.template,
        img: '',
        date: nowIso,
        fix_date: nowIso,
        created_at: nowIso,
        updated_at: nowIso,
      }
      projectsStore.addProject(newProject)

      // 记录操作日志
      await logProjectCreate(payload.title, newProject.id)

      // 通知主页统计更新
      if (typeof window !== 'undefined') {
        window.dispatchEvent(new CustomEvent('slens:data:changed', {
          detail: { entity: 'project', action: 'create', id: newProject.id }
        }))
      }
      createOpen.value = false
    } else {
      ElMessage.error(res?.message || 'Creation failed!')
    }
  } catch (e) {
    console.error('[SLens] create project error:', e)
    ElMessage.error('Creation failed!')
  } finally {
    creating.value = false
  }
}

// Import Script 功能
const handleImportScript = (): void => {
  scriptForm.value = { title: '', content: '' }
  uploadedFile.value = null
  importScriptOpen.value = true
}

// 处理文件上传
const handleFileUpload = (event: Event) => {
  const target = event.target as HTMLInputElement
  const file = target.files?.[0]
  if (file) {
    uploadedFile.value = file
    const reader = new FileReader()
    reader.onload = (e) => {
      scriptForm.value.content = e.target?.result as string || ''
    }
    reader.readAsText(file)
    // 如果没有设置标题，使用文件名
    if (!scriptForm.value.title) {
      scriptForm.value.title = file.name.replace(/\.[^/.]+$/, '')
    }
  }
}

// 提交 Import Script
const submitImportScript = async () => {
  try {
    if (!user.value) {
      const loaded = userStore.loadUser()
      if (loaded) user.value = loaded
    }
    const userId = user.value?.id ?? user.value?.user_id
    if (!userId) {
      ElMessage.error('Please log in first!')
      await router.replace('/login')
      return
    }

    if (!scriptForm.value.title.trim()) {
      ElMessage.error('Please enter the project title!')
      return
    }

    if (!scriptForm.value.content.trim()) {
      ElMessage.error('Please upload a script file or enter content!')
      return
    }

    importingScript.value = true
    const payload = {
      title: scriptForm.value.title.trim(),
      type: 'Script',
      user_id: userId,
      content: scriptForm.value.content.trim()
    }

    const res = await post('/slens/api/projects', payload)
    if (res && (res.code === 201 || res.code === 200)) {
      ElMessage.success('Script project created successfully! 📝✨')
      // 构造一个新项目对象并写入全局 store
      const nowIso = new Date().toISOString()
      const newProject = {
        id: res?.data?.id ?? Date.now(),
        title: payload.title,
        type: payload.type,
        template: '',
        img: '',
        date: nowIso,
        fix_date: nowIso,
        created_at: nowIso,
        updated_at: nowIso,
      }
      projectsStore.addProject(newProject)

      // 记录操作日志
      await logProjectCreate(payload.title, newProject.id)

      // 记录导入操作
      const fileName = uploadedFile.value?.name || 'script_content'
      await logImport('Script', fileName)

      // 通知主页统计更新
      if (typeof window !== 'undefined') {
        window.dispatchEvent(new CustomEvent('slens:data:changed', {
          detail: { entity: 'project', action: 'create', id: newProject.id }
        }))
      }
      importScriptOpen.value = false
    } else {
      ElMessage.error(res?.message || 'Creation failed!')
    }
  } catch (e) {
    console.error('[SLens] import script error:', e)
    ElMessage.error('Import failed!')
  } finally {
    importingScript.value = false
  }
}

const handleBrowseTemplates = (): void => {
  router.push('/template')
}

const handleExportPDF = (): void => {
  // 跳转到导出页面，提供默认的导出类型
  router.push('/export?type=shooting_plan')
}

// 获取用户信息（按标签页隔离）
const getUserInfo = async (): Promise<void> => {
  try {
    const loaded = userStore.loadUser()
    if (!loaded) {
      await router.push('/login')
      return
    }
    user.value = loaded
  } catch (error) {
    console.error('Failed to get user info:', error)
    await router.push('/login')
  }
}

// 初始化数据
const initializeData = async (): Promise<void> => {
  loading.value = true
  error.value = null

  try {
    await getUserInfo()
    if (user.value) {
      await Promise.all([
        fetchStatistics(),
        fetchShootingPlans(),
        // 加载模板数据
        templatesStore.initializeUserTemplates(user.value.id?.toString() || user.value.user_id?.toString() || '')
      ])
    }
  } finally {
    loading.value = false
  }
}

// 生命周期
onMounted(() => {
  loadSearchHistory()
  initializeData()
  userStore.setupStorageListener()
})

// 监听全局数据变更事件，创建项目/模板等后主动刷新统计与画廊
type DataChangedDetail = {
  entity: 'project' | 'template' | 'shooting_plan' | 'shot' | string
  action: 'create' | 'update' | 'delete' | string
  id?: number | string
}

const handleDataChanged = (e: Event) => {
  const detail = (e as CustomEvent<DataChangedDetail>).detail
  console.log('[SLens] Data changed event:', detail)
  // 简单起见：任何相关实体的变更都刷新统计与拍摄计划
  Promise.all([
    fetchStatistics(),
    fetchShootingPlans(),
    // 如果用户信息存在，也重新加载模板数据
    user.value ? templatesStore.initializeUserTemplates(user.value.id?.toString() || user.value.user_id?.toString() || '') : Promise.resolve()
  ]).catch(() => {})
}

const handleUserChanged = () => {
  // 用户切换后重新初始化
  initializeData()
}

if (typeof window !== 'undefined') {
  window.addEventListener('slens:data:changed', handleDataChanged)
  window.addEventListener('userChanged', handleUserChanged as EventListener)
}

onBeforeUnmount(() => {
  if (typeof window !== 'undefined') {
    window.removeEventListener('slens:data:changed', handleDataChanged)
    window.removeEventListener('userChanged', handleUserChanged as EventListener)
  }
})

// 若路由视图被 keep-alive 包裹，激活时也拉取一次
onActivated(() => {
  Promise.all([
    fetchStatistics(),
    fetchShootingPlans(),
    // 如果用户信息存在，也重新加载模板数据
    user.value ? templatesStore.initializeUserTemplates(user.value.id?.toString() || user.value.user_id?.toString() || '') : Promise.resolve()
  ]).catch(() => {})
})
</script>

<template>
  <div class="common-layout">
    <el-container>
      <el-header>
        <div class="search-container">
          <el-input
            v-model="searchInput"
            style="width: 100%;"
            size="large"
            placeholder="Search content..."
            :prefix-icon="Search"
            clearable
            @clear="handleClearSearch"
            @keyup.enter="handleSearch"
          />
        </div>
        <div class="show_picture"></div>
      </el-header>
      <el-main v-loading="isLoading" element-loading-text="Loading...">
        <!-- Error Alert -->
        <el-alert
          v-if="error"
          :title="error"
          type="error"
          show-icon
          :closable="false"
          style="margin: 20px;"
        />

        <div class="show_content" id="show_content1">
          <h2>SLens Features</h2>
          <!-- Features Introduction -->
          <div class="show_content_body">

            <div class="show_content_item">
              <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="size-6 svg_icon">
                <path stroke-linecap="round" stroke-linejoin="round" d="m2.25 15.75 5.159-5.159a2.25 2.25 0 0 1 3.182 0l5.159 5.159m-1.5-1.5 1.409-1.409a2.25 2.25 0 0 1 3.182 0l2.909 2.909m-18 3.75h16.5a1.5 1.5 0 0 0 1.5-1.5V6a1.5 1.5 0 0 0-1.5-1.5H3.75A1.5 1.5 0 0 0 2.25 6v12a1.5 1.5 0 0 0 1.5 1.5Zm10.5-11.25h.008v.008h-.008V8.25Zm.375 0a.375.375 0 1 1-.75 0 .375.375 0 0 1 .75 0Z" />
              </svg>
              <div class="show_content_text">
                <h4 class="show_content_title">Text - to - Image</h4>
                <p class="show_content_describe">Input scripts , output visual shots.</p>
              </div>
            </div>

            <div class="show_content_item">
              <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="size-6 svg_icon">
                <path stroke-linecap="round" stroke-linejoin="round" d="m21 7.5-9-5.25L3 7.5m18 0-9 5.25m9-5.25v9l-9 5.25M3 7.5l9 5.25M3 7.5v9l9 5.25m0-9v9" />
              </svg>
              <div class="show_content_text">
                <h4 class="show_content_title">Shot structuring</h4>
                <p class="show_content_describe">Scenes → Shots → Frames</p>
              </div>
            </div>

            <div class="show_content_item">
              <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="size-6 svg_icon">
                <path stroke-linecap="round" stroke-linejoin="round" d="M15.042 21.672 13.684 16.6m0 0-2.51 2.225.569-9.47 5.227 7.917-3.286-.672ZM12 2.25V4.5m5.834.166-1.591 1.591M20.25 10.5H18M7.757 14.743l-1.59 1.59M6 10.5H3.75m4.007-4.243-1.59-1.59" />
              </svg>
              <div class="show_content_text">
                <h4 class="show_content_title">One - Click Export</h4>
                <p class="show_content_describe">Export to PDF or image for easy sharing.</p>
              </div>
            </div>

            <div class="show_content_item">
              <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="size-6 svg_icon">
                <path stroke-linecap="round" stroke-linejoin="round" d="M14.25 6.087c0-.355.186-.676.401-.959.221-.29.349-.634.349-1.003 0-1.036-1.007-1.875-2.25-1.875s-2.25.84-2.25 1.875c0 .369.128.713.349 1.003.215.283.401.604.401.959v0a.64.64 0 0 1-.657.643 48.39 48.39 0 0 1-4.163-.3c.186 1.613.293 3.25.315 4.907a.656.656 0 0 1-.658.663v0c-.355 0-.676-.186-.959-.401a1.647 1.647 0 0 0-1.003-.349c-1.036 0-1.875 1.007-1.875 2.25s.84 2.25 1.875 2.25c.369 0 .713-.128 1.003-.349.283-.215.604-.401.959-.401v0c.31 0 .555.26.532.57a48.039 48.039 0 0 1-.642 5.056c1.518.19 3.058.309 4.616.354a.64.64 0 0 0 .657-.643v0c0-.355-.186-.676-.401-.959a1.647 1.647 0 0 1-.349-1.003c0-1.035 1.008-1.875 2.25-1.875 1.243 0 2.25.84 2.25 1.875 0 .369-.128.713-.349 1.003-.215.283-.4.604-.4.959v0c0 .333.277.599.61.58a48.1 48.1 0 0 0 5.427-.63 48.05 48.05 0 0 0 .582-4.717.532.532 0 0 0-.533-.57v0c-.355 0-.676.186-.959.401-.29.221-.634.349-1.003.349-1.035 0-1.875-1.007-1.875-2.25s.84-2.25 1.875-2.25c.37 0 .713.128 1.003.349.283.215.604.401.96.401v0a.656.656 0 0 0 .658-.663 48.422 48.422 0 0 0-.37-5.36c-1.886.342-3.81.574-5.766.689a.578.578 0 0 1-.61-.58v0Z" />
              </svg>
              <div class="show_content_text">
                <h4 class="show_content_title">API available</h4>
                <p class="show_content_describe">Call SLens from your tools.</p>
              </div>
            </div>

          </div>
        </div>

        <!-- Summary Stats -->
        <div class="show_content" id="show_stats">
          <el-row :gutter="16" class="stats_row">
            <el-col :xs="24" :sm="12" :md="6">
              <el-card class="statistic_card" shadow="hover">
                <el-statistic title="Projects" :value="anim.projects" />
              </el-card>
            </el-col>
            <el-col :xs="24" :sm="12" :md="6">
              <el-card class="statistic_card" shadow="hover">
                <el-statistic title="Shooting Plans" :value="anim.shooting_plans" />
              </el-card>
            </el-col>
            <el-col :xs="24" :sm="12" :md="6">
              <el-card class="statistic_card" shadow="hover">
                <el-statistic title="Templates" :value="anim.templates" />
              </el-card>
            </el-col>
            <el-col :xs="24" :sm="12" :md="6">
              <el-card class="statistic_card" shadow="hover">
                <el-statistic title="Shots" :value="anim.shots" />
              </el-card>
            </el-col>
          </el-row>
        </div>

        <!-- Quick Actions -->
        <div class="show_content" id="quick_actions">
          <h2>Quick Actions</h2>
          <div class="qa_grid">
            <el-button size="large" type="primary" plain class="custom-pink-button" @click="handleNewProject">
              <span class="qa_icon" aria-hidden="true">
                <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="currentColor" class="button_icon">
                  <path d="M8.75 3.75a.75.75 0 0 0-1.5 0v3.5h-3.5a.75.75 0 0 0 0 1.5h3.5v3.5a.75.75 0 0 0 1.5 0v-3.5h3.5a.75.75 0 0 0 0-1.5h-3.5v-3.5Z" />
                </svg>
              </span>
              New Project
            </el-button>
            <el-button size="large" type="success" plain class="custom-green-button" @click="handleImportScript">
              <span class="qa_icon" aria-hidden="true">
                <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="currentColor" class="button_icon">
                  <path fill-rule="evenodd" d="M4 2a1.5 1.5 0 0 0-1.5 1.5v9A1.5 1.5 0 0 0 4 14h8a1.5 1.5 0 0 0 1.5-1.5V6.621a1.5 1.5 0 0 0-.44-1.06L9.94 2.439A1.5 1.5 0 0 0 8.878 2H4Zm4.75 4.75a.75.75 0 0 0-1.5 0v1.5h-1.5a.75.75 0 0 0 0 1.5h1.5v1.5a.75.75 0 0 0 1.5 0v-1.5h1.5a.75.75 0 0 0 0-1.5h-1.5v-1.5Z" clip-rule="evenodd" />
                </svg>
              </span>
              Import Script
            </el-button>
            <el-button size="large" type="info" plain class="custom-purple-button" @click="handleBrowseTemplates">
              <span class="qa_icon" aria-hidden="true">
                <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="currentColor" class="button_icon">
                  <path d="M1 4a1 1 0 0 1 1-1h5a1 1 0 0 1 1 1v3a1 1 0 0 1-1 1H2a1 1 0 0 1-1-1V4ZM10 5a1 1 0 0 1 1-1h3a1 1 0 0 1 1 1v6a1 1 0 0 1-1 1h-3a1 1 0 0 1-1-1V5ZM4 10a1 1 0 0 0-1 1v1a1 1 0 0 0 1 1h4a1 1 0 0 0 1-1v-1a1 1 0 0 0-1-1H4Z" />
                </svg>
              </span>
              Browse Templates
            </el-button>
            <el-button size="large" type="warning" plain class="custom-yellow-button" @click="handleExportPDF">
              <span class="qa_icon" aria-hidden="true">
                <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="currentColor" class="button_icon">
                  <path d="M8 1a.75.75 0 0 1 .75.75V5h-1.5V1.75A.75.75 0 0 1 8 1ZM7.25 5v4.44L6.03 8.22a.75.75 0 0 0-1.06 1.06l2.5 2.5a.75.75 0 0 0 1.06 0l2.5-2.5a.75.75 0 1 0-1.06-1.06L8.75 9.44V5H11a2 2 0 0 1 2 2v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2h2.25Z" />
                </svg>
              </span>
              Export PDF/OtherR
            </el-button>
          </div>
        </div>

        <div class="show_content" id="show_content2">
          <h2>How It Works</h2>

          <div class="show_content_process">
            <div class="step" id="step1">
              <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="size-6 svg_icon step_icon">
                <path stroke-linecap="round" stroke-linejoin="round" d="M3 16.5v2.25A2.25 2.25 0 0 0 5.25 21h13.5A2.25 2.25 0 0 0 21 18.75V16.5m-13.5-9L12 3m0 0 4.5 4.5M12 3v13.5" />
              </svg>
              <span class="step_text">Write or import script</span>
            </div>

            <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="size-6 svg_icon process_arrow">
              <path stroke-linecap="round" stroke-linejoin="round" d="M13.5 4.5 21 12m0 0-7.5 7.5M21 12H3" />
            </svg>

            <div class="step" id="step2">
              <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="size-6 svg_icon step_icon">
                <path stroke-linecap="round" stroke-linejoin="round" d="M3.375 19.5h17.25m-17.25 0a1.125 1.125 0 0 1-1.125-1.125M3.375 19.5h1.5C5.496 19.5 6 18.996 6 18.375m-3.75 0V5.625m0 12.75v-1.5c0-.621.504-1.125 1.125-1.125m18.375 2.625V5.625m0 12.75c0 .621-.504 1.125-1.125 1.125m1.125-1.125v-1.5c0-.621-.504-1.125-1.125-1.125m0 3.75h-1.5A1.125 1.125 0 0 1 18 18.375M20.625 4.5H3.375m17.25 0c.621 0 1.125.504 1.125 1.125M20.625 4.5h-1.5C18.504 4.5 18 5.004 18 5.625m3.75 0v1.5c0 .621-.504 1.125-1.125 1.125M3.375 4.5c-.621 0-1.125.504-1.125 1.125M3.375 4.5h1.5C5.496 4.5 6 5.004 6 5.625m-3.75 0v1.5c0 .621.504 1.125 1.125 1.125m0 0h1.5m-1.5 0c-.621 0-1.125.504-1.125 1.125v1.5c0 .621.504 1.125 1.125 1.125m1.5-3.75C5.496 8.25 6 7.746 6 7.125v-1.5M4.875 8.25C5.496 8.25 6 8.754 6 9.375v1.5m0-5.25v5.25m0-5.25C6 5.004 6.504 4.5 7.125 4.5h9.75c.621 0 1.125.504 1.125 1.125m1.125 2.625h1.5m-1.5 0A1.125 1.125 0 0 1 18 7.125v-1.5m1.125 2.625c-.621 0-1.125.504-1.125 1.125v1.5m2.625-2.625c.621 0 1.125.504 1.125 1.125v1.5c0 .621-.504 1.125-1.125 1.125M18 5.625v5.25M7.125 12h9.75m-9.75 0A1.125 1.125 0 0 1 6 10.875M7.125 12C6.504 12 6 12.504 6 13.125m0-2.25C6 11.496 5.496 12 4.875 12M18 10.875c0 .621-.504 1.125-1.125 1.125M18 10.875c0 .621.504 1.125 1.125 1.125m-2.25 0c.621 0 1.125.504 1.125 1.125m-12 5.25v-5.25m0 5.25c0 .621.504 1.125 1.125 1.125h9.75c.621 0 1.125-.504 1.125-1.125m-12 0v-1.5c0-.621-.504-1.125-1.125-1.125M18 18.375v-5.25m0 5.25v-1.5c0-.621.504-1.125 1.125-1.125M18 13.125v1.5c0 .621.504 1.125 1.125 1.125M18 13.125c0-.621.504-1.125 1.125-1.125M6 13.125v1.5c0 .621-.504 1.125-1.125 1.125M6 13.125C6 12.504 5.496 12 4.875 12m-1.5 0h1.5m-1.5 0c-.621 0-1.125.504-1.125 1.125v1.5c0 .621.504 1.125 1.125 1.125M19.125 12h1.5m0 0c.621 0 1.125.504 1.125 1.125v1.5c0 .621-.504 1.125-1.125 1.125m-17.25 0h1.5m14.25 0h1.5" />
              </svg>
              <span class="step_text">Analyze the text and</span>
              <span class="step_text">create storyboard sketches</span>
            </div>

            <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="size-6 svg_icon process_arrow">
              <path stroke-linecap="round" stroke-linejoin="round" d="M13.5 4.5 21 12m0 0-7.5 7.5M21 12H3" />
            </svg>

            <div class="step" id="step3">
              <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="size-6 svg_icon step_icon">
                <path stroke-linecap="round" stroke-linejoin="round" d="M3 16.5v2.25A2.25 2.25 0 0 0 5.25 21h13.5A2.25 2.25 0 0 0 21 18.75V16.5M16.5 12 12 16.5m0 0L7.5 12m4.5 4.5V3" />
              </svg>
              <span class="step_text">Refine frames export</span>
              <span class="step_text"> them when ready</span>
            </div>
          </div>
        </div>

        <!-- Gallery -->
        <div class="show_content" id="example_gallery">
          <div class="gallery-header">
            <h2>Gallery</h2>
            <div v-if="searchInput.trim()" class="search-stats">
              <span class="search-count">
                {{ filteredShootingPlans.length }} of {{ shootingPlans.length }} plans
              </span>
            </div>
          </div>

          <!-- Search Status Display -->
          <div v-if="searchInput.trim() && !hasFilteredShootingPlans" class="search-no-results">
            <el-empty description="No results found for your search." />
            <p class="search-hint">Try searching for project titles, locations, or time periods.</p>
          </div>

          <!-- Default Example Cards (displayed when no shooting plan data) -->
          <template v-else-if="!hasShootingPlans">
              <el-empty description="No shooting plans found." />
          </template>

          <div v-else class="example_grid">
            <!-- Dynamic Shooting Plan Cards -->
            <div
              v-for="plan in filteredShootingPlans"
              :key="plan.id"
              class="example_card"
              @click="handlePlanClick(plan)"
            >
              <div
                class="example_thumb"
                :style="{
                  backgroundImage: plan.first_lens_image
                    ? `url(${plan.first_lens_image})`
                    : 'url(../../assets/images/homepage_show1.jpg)'
                }"
              >
              </div>
              <div class="example_meta">
                <div class="example_title">{{ plan.scenes_title }}</div>
                <div class="example_sub">
                  <div class="plan_info">
                    <div class="plan_time_location">
                      <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor" class="info_icon">
                        <path fill-rule="evenodd" d="M12 2.25c-5.385 0-9.75 4.365-9.75 9.75s4.365 9.75 9.75 9.75 9.75-4.365 9.75-9.75S17.385 2.25 12 2.25ZM12.75 6a.75.75 0 0 0-1.5 0v6c0 .414.336.75.75.75h4.5a.75.75 0 0 0 0-1.5h-3.75V6Z" clip-rule="evenodd" />
                      </svg>
                      <span>{{ formatTime(plan.created_at) }}</span>
                      <span>{{ getTimePeriodText(plan.time_period) }}</span>
                      <span>{{ getLocationText(plan.interior_or_exterior) }}</span>
                    </div>
                    <div class="plan_location">
                      <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor" class="info_icon">
                        <path fill-rule="evenodd" d="M11.54 22.351l.07.04.028.016a.76.76 0 0 0 .723 0l.028-.015.071-.041a16.975 16.975 0 0 0 1.144-.742 19.58 19.58 0 0 0 2.683-2.282c1.944-1.99 3.963-4.98 3.963-8.827a8.25 8.25 0 0 0-16.5 0c0 3.846 2.02 6.837 3.963 8.827a19.58 19.58 0 0 0 2.682 2.282 16.975 16.975 0 0 0 1.145.742ZM12 13.5a3 3 0 1 0 0-6 3 3 0 0 0 0 6Z" clip-rule="evenodd" />
                      </svg>
                      <span>{{ plan.shooting_location || 'Null' }}</span>
                    </div>
                  </div>
                  <div class="lens_info">
                    <span>Shots {{ plan.lenses_count || 0 }}</span>
                    <span>{{ getLocationText(plan.interior_or_exterior) }}</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </el-main>
    </el-container>

    <!-- 新建项目弹窗 -->
    <el-dialog v-model="createOpen" title="Create Project" width="380px" :close-on-click-modal="false">
      <el-form label-width="90px">
        <el-form-item label="Title">
          <el-input v-model="form.title" placeholder="Untitled Project" maxlength="100" show-word-limit />
        </el-form-item>
        <el-form-item label="Type">
          <el-select v-model="form.type" style="width: 100%">
            <el-option label="Storyboard" value="Storyboard" />
            <el-option label="Script" value="Script" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="form.type === 'Storyboard'" label="Template">
          <el-select v-model="form.template" style="width: 100%" placeholder="Select template">
            <el-option
              v-for="template in templatesStore.allTemplates"
              :key="template.id"
              :label="template.name"
              :value="template.id"
            />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <div class="dialog-footer">
          <el-button @click="createOpen = false" :disabled="creating">Cancel</el-button>
          <el-button type="primary" @click="submitCreate" :loading="creating">Create</el-button>
        </div>
      </template>
    </el-dialog>

    <!-- Import Script 弹窗 -->
    <el-dialog v-model="importScriptOpen" title="Import Script" width="500px" :close-on-click-modal="false">
      <el-form label-width="90px">
        <el-form-item label="Title">
          <el-input v-model="scriptForm.title" placeholder="Script Project Title" maxlength="100" show-word-limit />
        </el-form-item>
        <el-form-item label="Upload File">
          <el-upload
            :auto-upload="false"
            :show-file-list="false"
            accept=".txt,.md,.doc,.docx"
            @change="handleFileUpload"
          >
            <el-button type="primary" plain>
              <el-icon><Upload /></el-icon>
              Choose File
            </el-button>
          </el-upload>
          <div v-if="uploadedFile" class="file-info">
            <el-icon><Document /></el-icon>
            {{ uploadedFile.name }}
          </div>
        </el-form-item>
        <el-form-item label="Content">
          <el-input
            v-model="scriptForm.content"
            type="textarea"
            :rows="8"
            placeholder="Or paste your script content here..."
            maxlength="10000"
            show-word-limit
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <div class="dialog-footer">
          <el-button @click="importScriptOpen = false" :disabled="importingScript">Cancel</el-button>
          <el-button type="primary" @click="submitImportScript" :loading="importingScript">Create</el-button>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.common-layout {
  min-height: 100%;
  background-color: white;
  border-radius: 15px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
}

.el-header {
  width: 100%;
  height: 268px !important;
  display: flex;
  flex-direction: column;
  align-items: center;
  margin-top: 3vh;
}

.search-container {
  width: 35%;
  margin-bottom: 1rem;
}
.show_picture {
  width: 100%;
  height: 90%;
  background-image: url("../../assets/images/homepage_show1.jpg");
  background-size: cover;
  background-repeat: no-repeat;
  border-radius: 10px;
  margin-top: 4vh;
  box-shadow: 0 8px 25px rgba(0, 0, 0, 0.15), 0 4px 12px rgba(0, 0, 0, 0.1);
  transition: box-shadow 0.3s ease, transform 0.3s ease;
}

.show_picture:hover {
  box-shadow: 0 12px 35px rgba(0, 0, 0, 0.2), 0 6px 16px rgba(0, 0, 0, 0.15);
  transform: translateY(-2px);
}

.el-main {
  padding: 0 !important;
}
h2 {
  cursor: default;
}
#show_content1 {
  width: 90%;
  height: auto;
  padding: 4vh 5vh;
}
.show_content_body {
  width: 100%;
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  grid-auto-rows: auto;
  gap: 1.5vh 2.5vh;
  align-items: stretch;
}
.svg_icon {
  width: 30px;
  height: 30px;
}
.show_content_item {
  min-width: 40%;
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  border-radius: 10px;
  gap: 12px;
  transition: all 0.2s ease-in-out;
  padding: 0.5vh 1vh;
}
.show_content_item:hover {
  background-color: rgb(253, 236, 243) !important;
  transform: translateY(-2px);
  box-shadow: 0 4px 10px rgba(0,0,0,0.08);
}
.show_content_text {
  display: flex;
  flex-direction: column;
  justify-content: center;
  cursor: default;
}
.show_content_title {
  margin: 0 2vh;
  font-weight: 600;
  font-size: 1.2rem;
}
.show_content_describe {
  margin: 0 2vh;
  color: var(--el-text-color-secondary);
  font-size: var(--el-font-size-base);
  line-height: 1.6;
}

#show_content2 {
  background: linear-gradient(90deg, #f3f8f6 0%, #f9fbfa 100%);
  height: auto;
  border-radius: 12px;
  box-shadow: 0 4px 12px rgba(0,0,0,0.1);
  padding: 1vh 5vh 4vh;
}
#show_content2 h2 {
  text-align: center;
  margin-bottom: 2vh;
  font-weight: 600;
}
.show_content_process {
  display: grid;
  grid-template-columns: 1fr auto 1fr auto 1fr; /* step, arrow, step, arrow, step */
  align-items: start;   /* top-align all cells */
  margin-top: 2vh;
  gap: 24px;
}
.step {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: flex-start;  /* keep content starting at the top */
  min-height: 110px;            /* unify step heights to align with arrows */
}
.process_arrow {
  align-self: center;   /* vertically center arrows relative to the grid cell */
  justify-self: center;
}
.step .svg_icon {
  width: 36px;
  height: 36px;
}
.step_text {
  font-size: 0.95rem;
  text-align: center;
  color: #555;
  cursor: default;
}

.step_icon {
  border: 1px solid var(--el-text-color-secondary);
  border-radius: 10px;
  padding: 0.5vh;
  margin-bottom: 1vh;
}

/* 新内容 */
#show_stats {
  padding: 0 5vh 2vh 5vh;
}

.stats_row { margin-top: 8px; }
.statistic_card {
  background: linear-gradient(180deg, #ffffff, #f7fafc);
  border: 1px solid rgba(0,0,0,0.06);
  border-radius: 12px;
}
.statistic_card :deep(.el-statistic__content) {
  font-weight: 700;
  font-size: 1.6rem;
}
.statistic_card :deep(.el-statistic) {
  display: flex;
  flex-direction: column;
  align-items: center;
}
.statistic_card :deep(.el-statistic__head) {
  color: var(--el-text-color-secondary);
}

#quick_actions { padding: 2vh 5vh; }
.qa_grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 16px;
  max-width: 100%;
}

/* 响应式布局优化 */
@media (max-width: 768px) {
  .qa_grid {
    grid-template-columns: repeat(2, 1fr);
    gap: 12px;
  }
}

@media (max-width: 480px) {
  .qa_grid {
    grid-template-columns: 1fr;
    gap: 10px;
  }

  #quick_actions {
    padding: 1vh 3vh;
  }
}

@media (min-width: 1200px) {
  .qa_grid {
    grid-template-columns: repeat(4, 1fr);
    max-width: 1200px;
    margin: 0 auto;
  }
}
.qa_icon {
  margin-right: 1vh;
  display: inline-flex;
  align-items: center;
}

.button_icon {
  width: 16px;
  height: 16px;
  fill: currentColor;
}

/* 按钮响应式优化 */
.el-button.is-large {
  width: 100%;
  height: 48px; /* 固定高度而不是最小高度 */
  font-size: 14px;
  padding: 12px 16px;
  display: flex;
  align-items: center;
  justify-content: center;
  white-space: nowrap; /* 防止文本换行 */
}

@media (max-width: 768px) {
  .el-button.is-large {
    height: 44px; /* 固定高度 */
    font-size: 13px;
    padding: 10px 14px;
  }
}

@media (max-width: 480px) {
  .el-button.is-large {
    height: 40px; /* 固定高度 */
    font-size: 12px;
    padding: 8px 12px;
  }

  .qa_icon {
    margin-right: 6px;
  }

  .qa_icon svg {
    width: 16px;
    height: 16px;
  }
}

/* 自定义按钮颜色 */
.custom-pink-button {
  background-color: #f59fc2 !important;
  border-color: #f59fc2 !important;
  color: white !important;
}

.custom-pink-button:hover {
  background-color: #f472b6 !important;
  border-color: #f472b6 !important;
  color: white !important;
}

.custom-green-button {
  background-color: #67c23a !important;
  border-color: #67c23a !important;
  color: white !important;
}

.custom-green-button:hover {
  background-color: #5daf34 !important;
  border-color: #5daf34 !important;
  color: white !important;
}

.custom-purple-button {
  background-color: #a78bfa !important;
  border-color: #a78bfa !important;
  color: white !important;
}

.custom-purple-button:hover {
  background-color: #8b5cf6 !important;
  border-color: #8b5cf6 !important;
  color: white !important;
}

.custom-yellow-button {
  background-color: #ffe17a !important;
  border-color: #ffe17a !important;
  color: #333 !important;
}

.custom-yellow-button:hover {
  background-color: #ffd700 !important;
  border-color: #ffd700 !important;
  color: white !important;
}

#example_gallery { padding: 4vh 5vh; }
.example_grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 18px;
}
.example_card {
  border: 1px solid rgba(0,0,0,0.06);
  border-radius: 12px;
  background: #fff;
  overflow: hidden;
  box-shadow: 0 2px 8px rgba(0,0,0,0.06);
  transition: transform .18s ease, box-shadow .18s ease;
  cursor: pointer;
}
.example_card:hover {
  transform: translateY(-2px);
  box-shadow: 0 6px 16px rgba(0,0,0,0.10);
}
.example_thumb {
  height: 140px;
  background-image: url("../../assets/images/homepage_show1.jpg");
  background-size: cover;
  background-position: center;
  position: relative;
}
.overlay_text {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.6);
  color: white;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 0.9rem;
  font-weight: 500;
  text-align: center;
  padding: 10px;
}
.example_meta { padding: 10px 12px; }
.example_title { font-weight: 600; margin-bottom: 8px; }
.example_sub { color: var(--el-text-color-secondary); font-size: 0.9rem; }
.plan_info {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-bottom: 6px;
}
.plan_time_location, .plan_location {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 0.85rem;
}
.info_icon {
  width: 14px;
  height: 14px;
  color: var(--el-text-color-secondary);
}
.lens_info {
  display: flex;
  gap: 8px;
  font-size: 0.85rem;
  color: var(--el-text-color-secondary);
}

@media (max-width: 960px) {
  .stats_grid { grid-template-columns: repeat(2, 1fr); }
  .example_grid { grid-template-columns: 1fr; }
}
@media (max-width: 768px) {
  .show_content_process {
    grid-template-columns: 1fr;     /* stack */
  }
  .process_arrow {
    transform: rotate(90deg);
    margin: 6px 0;
    justify-self: center;
  }
  .step {
    min-height: auto;
  }
}
@media (max-width: 960px) {
  .show_content_body {
    grid-template-columns: 1fr;   /* 小屏单列 */
  }
}

/* 弹窗样式 */
.file-info {
  margin-top: 8px;
  padding: 8px 12px;
  background-color: #f5f7fa;
  border-radius: 4px;
  display: flex;
  align-items: center;
  gap: 8px;
  color: #606266;
  font-size: 14px;
}

.dialog-footer {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
}

/* 搜索相关样式 */
.search-no-results {
  text-align: center;
  padding: 2rem 0;
}

.search-hint {
  color: #6b7280;
  font-size: 14px;
  margin-top: 1rem;
}

.gallery-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 1rem;
}

.search-stats {
  display: flex;
  align-items: center;
}

.search-count {
  color: #6b7280;
  font-size: 14px;
  background: #f3f4f6;
  padding: 4px 12px;
  border-radius: 12px;
}

/* 搜索高亮效果 */
.search-highlight {
  animation: searchPulse 2s ease-in-out;
  border: 2px solid #409eff !important;
  box-shadow: 0 0 20px rgba(64, 158, 255, 0.3) !important;
}

@keyframes searchPulse {
  0% {
    transform: scale(1);
    box-shadow: 0 0 20px rgba(64, 158, 255, 0.3);
  }
  50% {
    transform: scale(1.02);
    box-shadow: 0 0 30px rgba(64, 158, 255, 0.5);
  }
  100% {
    transform: scale(1);
    box-shadow: 0 0 20px rgba(64, 158, 255, 0.3);
  }
}
</style>

