<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { useRouter } from 'vue-router'
import {
  Fold as IconFold,
  Expand as IconExpand,
} from '@element-plus/icons-vue'

import { post } from '@/utils/http'
import { ElMessage, ElPopover } from 'element-plus'
import { useProjectsStore } from '@/stores/projects'
import { useUserStore } from '@/stores/user'
import { useTemplatesStore } from '@/stores/templates'
import { logProjectCreate } from '@/utils/transactionLogger'

/** 扩展区 */
const open = ref(true)

// 新建项目对话框 & 表单
const createOpen = ref(false)
const creating = ref(false)
const user = ref<any>(null)
const form = ref<{ title: string; type: string; template: string }>({
  title: '',
  type: 'Storyboard',
  template: 'default',
})

const projectsStore = useProjectsStore()
const userStore = useUserStore()
const templatesStore = useTemplatesStore()

// 弹窗状态
const userInfoDialogVisible = ref(false)
const quitConfirmDialogVisible = ref(false)

const MENU_WIDTH = 70       // 菜单栏固定宽度
const EXPAND_OPEN = 285     // 扩展区展开时的宽度

const toggleExpand = () => (open.value = !open.value)

// 新建项目弹窗
const openCreateDialog = () => {
  form.value = { title: '', type: 'Storyboard', template: 'default' }
  createOpen.value = true
  // 确保模板数据已加载
  loadTemplatesIfNeeded()
}

// 加载模板数据
const loadTemplatesIfNeeded = async () => {
  if (templatesStore.allTemplates.length === 0) {
    await templatesStore.initializeUserTemplates()
  }
}
// 提交新建项目
const submitCreate = async () => {
  try {
    // 确保用户信息（按标签页隔离）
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
      // 构造一个新项目对象并写入全局 store，列表即时更新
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

const route = useRoute()
const activeMenu = computed(() => {
  // 如果是 Project 的子页面，返回 'project'
  if (route.name === 'project_children' || route.path.startsWith('/project')) {
    return 'project'
  }
  return route.name
})
const isActive = (index: string) => activeMenu.value === index

const router = useRouter()
const logout = () => {
  console.log('[Logout] Starting logout process...')

  // 清理项目状态
  projectsStore.clear()

  // 只清理当前标签页的用户状态
  userStore.clearUser()

  // 清理sessionStorage中的用户相关数据，但保留tabId
  const tabId = sessionStorage.getItem('tabId')
  sessionStorage.clear()
  if (tabId) {
    sessionStorage.setItem('tabId', tabId)
  }

  console.log('[Logout] Logout completed, redirecting to login...')
  router.replace('/login')
}

// 处理用户信息弹窗
const handleUserInfo = () => {
  userInfoDialogVisible.value = true
}

// 处理退出确认
const handleQuitConfirm = () => {
  quitConfirmDialogVisible.value = true
}

// 确认退出
const confirmQuit = () => {
  quitConfirmDialogVisible.value = false
  logout()
}

// 处理 Notice 按钮点击
const handleNotice = () => {
  router.push('/notice')
}

onMounted(async () => {
  try {
    const loaded = userStore.loadUser()
    if (loaded) {
      user.value = loaded
      // 加载模板数据
      await loadTemplatesIfNeeded()
    }
    userStore.setupStorageListener()
  } catch {}
})
</script>

<template>
  <!-- 外层：三列 = 菜单栏 扩展区 右侧主区 -->
  <div class="slens-shell" style="background: linear-gradient(180deg, rgba(243,232,255,0.8), rgba(224,242,254,0.8));">

  <!--  菜单栏  -->
    <aside class="menu" :style="{ width: MENU_WIDTH + 'px' }">
      <div class="menu-top">
        <el-button text @click="toggleExpand" :title="open ? 'fold' : 'expand'">
          <el-icon><component :is="open ? IconFold : IconExpand" /></el-icon>
        </el-button>
      </div>
      <div class="menu-button" style="margin-bottom: 2.5vh">
        <el-button text class="hover-icon-btn" @click="openCreateDialog" id="new_button">
          <el-icon class="default-icon">
            <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="size-6">
              <path stroke-linecap="round" stroke-linejoin="round" d="M12 9v6m3-3H9m12 0a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z" />
            </svg>
          </el-icon>
          <el-icon class="hover-icon">
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor" class="size-6">
              <path fill-rule="evenodd" d="M12 2.25c-5.385 0-9.75 4.365-9.75 9.75s4.365 9.75 9.75 9.75 9.75-4.365 9.75-9.75S17.385 2.25 12 2.25ZM12.75 9a.75.75 0 0 0-1.5 0v2.25H9a.75.75 0 0 0 0 1.5h2.25V15a.75.75 0 0 0 1.5 0v-2.25H15a.75.75 0 0 0 0-1.5h-2.25V9Z" clip-rule="evenodd" />
            </svg>
          </el-icon>
        </el-button>
        <span class="menu-button_font">New</span>
      </div>

      <!--   菜单栏主要部分   -->
      <el-menu class="menu-list" :collapse="true" :default-active="activeMenu as any" router style="background: transparent !important;">
        <el-menu-item index="home" class="menu-item--home menu-item--accent">
          <el-icon v-if="isActive('home')">
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor" class="size-6">
              <path d="M11.47 3.841a.75.75 0 0 1 1.06 0l8.69 8.69a.75.75 0 1 0 1.06-1.061l-8.689-8.69a2.25 2.25 0 0 0-3.182 0l-8.69 8.69a.75.75 0 1 0 1.061 1.06l8.69-8.689Z" />
              <path d="m12 5.432 8.159 8.159c.03.03.06.058.091.086v6.198c0 1.035-.84 1.875-1.875 1.875H15a.75.75 0 0 1-.75-.75v-4.5a.75.75 0 0 0-.75-.75h-3a.75.75 0 0 0-.75.75V21a.75.75 0 0 1-.75.75H5.625a1.875 1.875 0 0 1-1.875-1.875v-6.198a2.29 2.29 0 0 0 .091-.086L12 5.432Z" />
            </svg>
          </el-icon>
          <el-icon v-else>
            <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="size-6">
              <path stroke-linecap="round" stroke-linejoin="round" d="m2.25 12 8.954-8.955c.44-.439 1.152-.439 1.591 0L21.75 12M4.5 9.75v10.125c0 .621.504 1.125 1.125 1.125H9.75v-4.875c0-.621.504-1.125 1.125-1.125h2.25c.621 0 1.125.504 1.125 1.125V21h4.125c.621 0 1.125-.504 1.125-1.125V9.75M8.25 21h8.25" />
            </svg>
          </el-icon>
        </el-menu-item>
        <span class="menu-button_font">Home</span>

        <el-menu-item index="project" class="menu-item--accent">
          <el-icon v-if="isActive('project')">
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor" class="size-6">
              <path d="M19.5 21a3 3 0 0 0 3-3v-4.5a3 3 0 0 0-3-3h-15a3 3 0 0 0-3 3V18a3 3 0 0 0 3 3h15ZM1.5 10.146V6a3 3 0 0 1 3-3h5.379a2.25 2.25 0 0 1 1.59.659l2.122 2.121c.14.141.331.22.53.22H19.5a3 3 0 0 1 3 3v1.146A4.483 4.483 0 0 0 19.5 9h-15a4.483 4.483 0 0 0-3 1.146Z" />
            </svg>
          </el-icon>
          <el-icon v-else>
            <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="size-6">
              <path stroke-linecap="round" stroke-linejoin="round" d="M2.25 12.75V12A2.25 2.25 0 0 1 4.5 9.75h15A2.25 2.25 0 0 1 21.75 12v.75m-8.69-6.44-2.12-2.12a1.5 1.5 0 0 0-1.061-.44H4.5A2.25 2.25 0 0 0 2.25 6v12a2.25 2.25 0 0 0 2.25 2.25h15A2.25 2.25 0 0 0 21.75 18V9a2.25 2.25 0 0 0-2.25-2.25h-5.379a1.5 1.5 0 0 1-1.06-.44Z" />
            </svg>
          </el-icon>
        </el-menu-item>
        <span class="menu-button_font">Project</span>

        <el-menu-item index="template" class="menu-item--accent">
          <el-icon v-if="isActive('template')">
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor" class="size-6">
              <path fill-rule="evenodd" d="M1.5 5.625c0-1.036.84-1.875 1.875-1.875h17.25c1.035 0 1.875.84 1.875 1.875v12.75c0 1.035-.84 1.875-1.875 1.875H3.375A1.875 1.875 0 0 1 1.5 18.375V5.625Zm1.5 0v1.5c0 .207.168.375.375.375h1.5a.375.375 0 0 0 .375-.375v-1.5a.375.375 0 0 0-.375-.375h-1.5A.375.375 0 0 0 3 5.625Zm16.125-.375a.375.375 0 0 0-.375.375v1.5c0 .207.168.375.375.375h1.5A.375.375 0 0 0 21 7.125v-1.5a.375.375 0 0 0-.375-.375h-1.5ZM21 9.375A.375.375 0 0 0 20.625 9h-1.5a.375.375 0 0 0-.375.375v1.5c0 .207.168.375.375.375h1.5a.375.375 0 0 0 .375-.375v-1.5Zm0 3.75a.375.375 0 0 0-.375-.375h-1.5a.375.375 0 0 0-.375.375v1.5c0 .207.168.375.375.375h1.5a.375.375 0 0 0 .375-.375v-1.5Zm0 3.75a.375.375 0 0 0-.375-.375h-1.5a.375.375 0 0 0-.375.375v1.5c0 .207.168.375.375.375h1.5a.375.375 0 0 0 .375-.375v-1.5ZM4.875 18.75a.375.375 0 0 0 .375-.375v-1.5a.375.375 0 0 0-.375-.375h-1.5a.375.375 0 0 0-.375.375v1.5c0 .207.168.375.375.375h1.5ZM3.375 15h1.5a.375.375 0 0 0 .375-.375v-1.5a.375.375 0 0 0-.375-.375h-1.5a.375.375 0 0 0-.375.375v1.5c0 .207.168.375.375.375Zm0-3.75h1.5a.375.375 0 0 0 .375-.375v-1.5A.375.375 0 0 0 4.875 9h-1.5A.375.375 0 0 0 3 9.375v1.5c0 .207.168.375.375.375Zm4.125 0a.75.75 0 0 0 0 1.5h9a.75.75 0 0 0 0-1.5h-9Z" clip-rule="evenodd" />
            </svg>
          </el-icon>
          <el-icon v-else>
            <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="size-6">
              <path stroke-linecap="round" stroke-linejoin="round" d="M3.375 19.5h17.25m-17.25 0a1.125 1.125 0 0 1-1.125-1.125M3.375 19.5h1.5C5.496 19.5 6 18.996 6 18.375m-3.75 0V5.625m0 12.75v-1.5c0-.621.504-1.125 1.125-1.125m18.375 2.625V5.625m0 12.75c0 .621-.504 1.125-1.125 1.125m1.125-1.125v-1.5c0-.621-.504-1.125-1.125-1.125m0 3.75h-1.5A1.125 1.125 0 0 1 18 18.375M20.625 4.5H3.375m17.25 0c.621 0 1.125.504 1.125 1.125M20.625 4.5h-1.5C18.504 4.5 18 5.004 18 5.625m3.75 0v1.5c0 .621-.504 1.125-1.125 1.125M3.375 4.5c-.621 0-1.125.504-1.125 1.125M3.375 4.5h1.5C5.496 4.5 6 5.004 6 5.625m-3.75 0v1.5c0 .621.504 1.125 1.125 1.125m0 0h1.5m-1.5 0c-.621 0-1.125.504-1.125 1.125v1.5c0 .621.504 1.125 1.125 1.125m1.5-3.75C5.496 8.25 6 7.746 6 7.125v-1.5M4.875 8.25C5.496 8.25 6 8.754 6 9.375v1.5m0-5.25v5.25m0-5.25C6 5.004 6.504 4.5 7.125 4.5h9.75c.621 0 1.125.504 1.125 1.125m1.125 2.625h1.5m-1.5 0A1.125 1.125 0 0 1 18 7.125v-1.5m1.125 2.625c-.621 0-1.125.504-1.125 1.125v1.5m2.625-2.625c.621 0 1.125.504 1.125 1.125v1.5c0 .621-.504 1.125-1.125 1.125M18 5.625v5.25M7.125 12h9.75m-9.75 0A1.125 1.125 0 0 1 6 10.875M7.125 12C6.504 12 6 12.504 6 13.125m0-2.25C6 11.496 5.496 12 4.875 12M18 10.875c0 .621-.504 1.125-1.125 1.125M18 10.875c0 .621.504 1.125 1.125 1.125m-2.25 0c.621 0 1.125.504 1.125 1.125m-12 5.25v-5.25m0 5.25c0 .621.504 1.125 1.125 1.125h9.75c.621 0 1.125-.504 1.125-1.125m-12 0v-1.5c0-.621-.504-1.125-1.125-1.125M18 18.375v-5.25m0 5.25v-1.5c0-.621.504-1.125 1.125-1.125M18 13.125v1.5c0 .621.504 1.125 1.125 1.125M18 13.125c0-.621.504-1.125 1.125-1.125M6 13.125v1.5c0 .621-.504 1.125-1.125 1.125M6 13.125C6 12.504 5.496 12 4.875 12m-1.5 0h1.5m-1.5 0c-.621 0-1.125.504-1.125 1.125v1.5c0 .621.504 1.125 1.125 1.125M19.125 12h1.5m0 0c.621 0 1.125.504 1.125 1.125v1.5c0 .621-.504 1.125-1.125 1.125m-17.25 0h1.5m14.25 0h1.5" />
            </svg>
          </el-icon>
        </el-menu-item>
        <span class="menu-button_font">Template</span>

        <el-menu-item index="script" class="menu-item--accent">
          <el-icon v-if="isActive('script')">
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor" class="size-6">
              <path fill-rule="evenodd" d="M5.625 1.5c-1.036 0-1.875.84-1.875 1.875v17.25c0 1.035.84 1.875 1.875 1.875h12.75c1.035 0 1.875-.84 1.875-1.875V12.75A3.75 3.75 0 0 0 16.5 9h-1.875a1.875 1.875 0 0 1-1.875-1.875V5.25A3.75 3.75 0 0 0 9 1.5H5.625ZM7.5 15a.75.75 0 0 1 .75-.75h7.5a.75.75 0 0 1 0 1.5h-7.5A.75.75 0 0 1 7.5 15Zm.75 2.25a.75.75 0 0 0 0 1.5H12a.75.75 0 0 0 0-1.5H8.25Z" clip-rule="evenodd" />
              <path d="M12.971 1.816A5.23 5.23 0 0 1 14.25 5.25v1.875c0 .207.168.375.375.375H16.5a5.23 5.23 0 0 1 3.434 1.279 9.768 9.768 0 0 0-6.963-6.963Z" />
            </svg>
          </el-icon>
          <el-icon v-else>
            <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="size-6">
              <path stroke-linecap="round" stroke-linejoin="round" d="M19.5 14.25v-2.625a3.375 3.375 0 0 0-3.375-3.375h-1.5A1.125 1.125 0 0 1 13.5 7.125v-1.5a3.375 3.375 0 0 0-3.375-3.375H8.25m0 12.75h7.5m-7.5 3H12M10.5 2.25H5.625c-.621 0-1.125.504-1.125 1.125v17.25c0 .621.504 1.125 1.125 1.125h12.75c.621 0 1.125-.504 1.125-1.125V11.25a9 9 0 0 0-9-9Z" />
            </svg>
          </el-icon>
        </el-menu-item>
        <span class="menu-button_font">Script</span>
      </el-menu>

      <!-- Notice -->
      <div class="menu-button" style="margin-top: 15vh">
        <el-popover
          content="Notice"
          placement="right"
          trigger="hover"
        >
          <template #reference>
            <el-button text class="hover-icon-btn basic_features__button" @click="handleNotice">
              <el-icon class="default-icon">
                <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="size-6">
                  <path stroke-linecap="round" stroke-linejoin="round" d="M14.857 17.082a23.848 23.848 0 0 0 5.454-1.31A8.967 8.967 0 0 1 18 9.75V9A6 6 0 0 0 6 9v.75a8.967 8.967 0 0 1-2.312 6.022c1.733.64 3.56 1.085 5.455 1.31m5.714 0a24.255 24.255 0 0 1-5.714 0m5.714 0a3 3 0 1 1-5.714 0" />
                </svg>
              </el-icon>
              <el-icon class="hover-icon">
                <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor" class="size-6">
                  <path fill-rule="evenodd" d="M5.25 9a6.75 6.75 0 0 1 13.5 0v.75c0 2.123.8 4.057 2.118 5.52a.75.75 0 0 1-.297 1.206c-1.544.57-3.16.99-4.831 1.243a3.75 3.75 0 1 1-7.48 0 24.585 24.585 0 0 1-4.831-1.244.75.75 0 0 1-.298-1.205A8.217 8.217 0 0 0 5.25 9.75V9Zm4.502 8.9a2.25 2.25 0 1 0 4.496 0 25.057 25.057 0 0 1-4.496 0Z" clip-rule="evenodd" />
                </svg>
              </el-icon>
            </el-button>
          </template>
        </el-popover>
      </div>

      <!-- User Information -->
      <div class="menu-button">
        <el-popover
          content="User"
          placement="right"
          trigger="hover"
        >
          <template #reference>
            <el-button text class="hover-icon-btn basic_features__button" @click="handleUserInfo">
              <el-icon class="default-icon">
                <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="size-6">
                  <path stroke-linecap="round" stroke-linejoin="round" d="M17.982 18.725A7.488 7.488 0 0 0 12 15.75a7.488 7.488 0 0 0-5.982 2.975m11.963 0a9 9 0 1 0-11.963 0m11.963 0A8.966 8.966 0 0 1 12 21a8.966 8.966 0 0 1-5.982-2.275M15 9.75a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z" />
                </svg>
              </el-icon>
              <el-icon class="hover-icon">
                <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor" class="size-6">
                  <path fill-rule="evenodd" d="M18.685 19.097A9.723 9.723 0 0 0 21.75 12c0-5.385-4.365-9.75-9.75-9.75S2.25 6.615 2.25 12a9.723 9.723 0 0 0 3.065 7.097A9.716 9.716 0 0 0 12 21.75a9.716 9.716 0 0 0 6.685-2.653Zm-12.54-1.285A7.486 7.486 0 0 1 12 15a7.486 7.486 0 0 1 5.855 2.812A8.224 8.224 0 0 1 12 20.25a8.224 8.224 0 0 1-5.855-2.438ZM15.75 9a3.75 3.75 0 1 1-7.5 0 3.75 3.75 0 0 1 7.5 0Z" clip-rule="evenodd" />
                </svg>
              </el-icon>
            </el-button>
          </template>
        </el-popover>
      </div>

      <!--   Quit   -->
      <div class="menu-button">
        <el-popover
          content="Quit"
          placement="right"
          trigger="hover"
        >
          <template #reference>
            <el-button text class="hover-icon-btn basic_features__button" @click="handleQuitConfirm">
              <el-icon>
                <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor" class="size-6">
                  <path fill-rule="evenodd" d="M7.5 3.75A1.5 1.5 0 0 0 6 5.25v13.5a1.5 1.5 0 0 0 1.5 1.5h6a1.5 1.5 0 0 0 1.5-1.5V15a.75.75 0 0 1 1.5 0v3.75a3 3 0 0 1-3 3h-6a3 3 0 0 1-3-3V5.25a3 3 0 0 1 3-3h6a3 3 0 0 1 3 3V9A.75.75 0 0 1 15 9V5.25a1.5 1.5 0 0 0-1.5-1.5h-6Zm5.03 4.72a.75.75 0 0 1 0 1.06l-1.72 1.72h10.94a.75.75 0 0 1 0 1.5H10.81l1.72 1.72a.75.75 0 1 1-1.06 1.06l-3-3a.75.75 0 0 1 0-1.06l3-3a.75.75 0 0 1 1.06 0Z" clip-rule="evenodd" />
                </svg>
              </el-icon>
            </el-button>
          </template>
        </el-popover>
      </div>
    </aside>

    <!--  新建项目模态框  -->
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

    <!-- 左侧扩展内容 -->
    <aside class="left-expand" :style="{ width: (open ? EXPAND_OPEN : 0) + 'px' }" :aria-hidden="!open">
      <el-scrollbar>
        <div class="placeholder">
          <router-view name="page_content"></router-view>
        </div>
      </el-scrollbar>
    </aside>

    <!-- 右侧主内容 -->
    <main class="main-pane">
      <router-view name="main_content"></router-view>
    </main>

    <!-- 用户信息弹窗 -->
    <el-dialog v-model="userInfoDialogVisible" title="User Information" width="60vh" :close-on-click-modal="false">
      <div class="user-info-content">
        <div class="user-avatar-section">
          <div class="user-avatar-large">
            <span class="avatar-text-large">{{ userStore.user?.username?.charAt(0)?.toUpperCase() || 'U' }}</span>
          </div>
          <div class="user-basic-info">
            <h3 class="user-name-large">{{ userStore.user?.username || 'Guest User' }}</h3>
            <p class="user-email-large">{{ userStore.user?.email || 'No email provided' }}</p>
            <p class="user-role-large">{{ userStore.user?.permissions === 1 ? 'Super' : userStore.user?.permissions === 0 ? 'Free' : 'User' }}</p>
          </div>
        </div>

        <div class="user-stats-section">
          <div class="stat-card">
            <div class="stat-info">
              <div class="stat-number">{{ projectsStore.projects.length }}</div>
              <div class="stat-label">Projects</div>
            </div>
          </div>
          <div class="stat-card">
            <div class="stat-info">
              <div class="stat-number">{{ templatesStore.allTemplates.length }}</div>
              <div class="stat-label">Templates</div>
            </div>
          </div>
        </div>
      </div>

      <template #footer>
        <div class="dialog-footer">
          <el-button @click="userInfoDialogVisible = false">Close</el-button>
        </div>
      </template>
    </el-dialog>

    <!-- 退出确认弹窗 -->
    <el-dialog v-model="quitConfirmDialogVisible" title="Confirm Logout" width="60vh" :close-on-click-modal="false">
      <div class="quit-confirm-content">
        <div class="warning-icon">
          <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20" fill="currentColor" class="size-6" style="width: 5vh; height: 5vh;color: #f59fc2">
            <path fill-rule="evenodd" d="M18 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0Zm-8-5a.75.75 0 0 1 .75.75v4.5a.75.75 0 0 1-1.5 0v-4.5A.75.75 0 0 1 10 5Zm0 10a1 1 0 1 0 0-2 1 1 0 0 0 0 2Z" clip-rule="evenodd" />
          </svg>
        </div>
        <div class="warning-message">
          <h4>Are you sure you want to logout?</h4>
          <br>
          <p>All unsaved changes will be lost and you will be redirected to the login page.</p>
        </div>
      </div>

      <template #footer>
        <div class="dialog-footer">
          <el-button @click="quitConfirmDialogVisible = false">Cancel</el-button>
          <el-button type="danger" @click="confirmQuit">Logout</el-button>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.slens-shell {
  height: 100vh;
  display: flex;
  flex-direction: row;
  background: var(--el-bg-color);
}

/* 菜单栏 */
.menu {
  border-right: 1px solid var(--el-border-color);
  display: flex;
  flex-direction: column;
  min-width: 0;
  flex: 0 0 auto;
}
.menu-top {
  height: 56px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-bottom: 1px solid var(--el-border-color);
}
#new_button,
.basic_features__button {
  height: 6vh;
  padding: 1vh !important;
}
#new_button:hover,
.basic_features__button:hover {
  background-color: rgb(250, 220, 230) !important;
}


.menu-list {
  border-right: none;
  display: flex;
  flex-direction: column;
  align-items: center;
  width: 100%;
}
.el-menu-item {
  height: 6vh;
  margin-bottom: 1vh;
  padding: 1vh 1.5vh !important;
  border-radius: 16px;
}
.el-menu-item:hover {
  background-color: rgb(250, 220, 230) !important;
}


/* 扩展区 */
.left-expand {
  overflow: hidden;
  min-width: 0;
  flex: 0 0 auto;
  width: 285px;
  transition: width 0.25s ease;
}

/* 右侧主区 */
.main-pane {
  flex: 1 1 auto;
  padding: 16px;
  overflow: auto;
  min-width: 0;
}

/* 占位样式 */
.placeholder {
  padding: 1vh;
  color: var(--el-text-color-secondary);
  line-height: 1.6;
}

.menu-list :deep(.el-icon) {
  font-size: 24px;
}
.el-button :deep(.el-icon) {
  font-size: 24px;
}
.menu-button {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  margin: 1vh;
  padding: 0;
  color: var(--el-text-color-regular);
}
.menu-button .hover-icon-btn {
  padding: 0;
}
.menu-button:hover,
.menu-button .hover-icon-btn:hover {
  border-radius: 15px;
}
.menu-button .hover-icon-btn:hover { color: #f59fc2; }
.menu-button :deep(.el-icon) { font-size: 30px; }
.menu-button svg { width: 30px; height: 30px; }
.menu-button .hover-icon { display: none; }
.menu-button .hover-icon-btn:hover .default-icon { display: none; }
.menu-button .hover-icon-btn:hover .hover-icon { display: inline-block; }

.menu-button_font {
  font-size: 13px !important;
  font-family: AppleMyungjo,serif;
  color: #f59fc2;
  margin-bottom: 2.5vh;
  cursor: default;
}
.menu-list :deep(.menu-item--home.is-active .el-icon) {
  color: #f59fc2 !important;
}
.menu-list :deep(.menu-item--accent.is-active) {
  background-color: #f59fc2 !important;
  color: #f59fc2 !important;
  border-radius: 16px;
}
.menu-list :deep(.menu-item--accent.is-active .el-icon) {
  color: white !important;
}

/* 强制设置 Popover 紧凑宽度 */
:deep(.el-popover) {
  min-width: auto !important;
  width: auto !important;
  max-width: 80px !important;
  padding: 8px 12px !important;
}

/* 用户信息弹窗样式 */
.user-info-content {
  padding: 20px 0;
}

.user-avatar-section {
  display: flex;
  align-items: center;
  margin-bottom: 24px;
  padding-bottom: 20px;
  border-bottom: 1px solid var(--el-border-color-light);
}

.user-avatar-large {
  width: 80px;
  height: 80px;
  border-radius: 50%;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  margin-right: 20px;
}

.avatar-text-large {
  color: white;
  font-weight: 600;
  font-size: 32px;
}

.user-basic-info {
  flex: 1;
}

.user-name-large {
  margin: 0 0 8px 0;
  font-size: 24px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.user-email-large {
  margin: 0 0 4px 0;
  color: var(--el-text-color-regular);
  font-size: 16px;
}

.user-role-large {
  margin: 0;
  color: var(--el-text-color-secondary);
  font-size: 14px;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.user-stats-section {
  display: flex;
  gap: 16px;
}

.stat-card {
  flex: 1;
  display: flex;
  align-items: center;
  padding: 16px;
  background: var(--el-bg-color-page);
  border-radius: 12px;
  border: 1px solid var(--el-border-color-lighter);
}

.stat-icon {
  font-size: 24px;
  margin-right: 12px;
}

.stat-info {
  flex: 1;
}

.stat-number {
  font-size: 20px;
  font-weight: 600;
  color: var(--el-text-color-primary);
  margin-bottom: 4px;
}

.stat-label {
  font-size: 14px;
  color: var(--el-text-color-secondary);
}

/* 退出确认弹窗样式 */
.quit-confirm-content {
  display: flex;
  align-items: flex-start;
  padding: 20px 0;
}

.warning-icon {
  font-size: 32px;
  margin-right: 16px;
  margin-top: 4px;
}

.warning-message {
  flex: 1;
}

.warning-message h4 {
  margin: 0 0 8px 0;
  font-size: 18px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.warning-message p {
  margin: 0;
  color: var(--el-text-color-regular);
  line-height: 1.5;
}

.dialog-footer {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
}
</style>
