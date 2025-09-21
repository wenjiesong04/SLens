<script setup lang="ts">
import {ref, computed, onMounted, onUnmounted} from 'vue'
import {useRouter} from 'vue-router'
import {get, patch, del} from '@/utils/http'
import {useUserStore} from '@/stores/user'
import {ElMessage, ElMessageBox} from 'element-plus'
import {RefreshLeft, Delete} from '@element-plus/icons-vue'

const router = useRouter()
const userStore = useUserStore()
const user = ref<any>(null)

// 已删除的项目列表
const deletedProjects = ref<any[]>([])
const deletedTemplates = ref<any[]>([])
const deletedPlans = ref<any[]>([])
const loading = ref(false)

// 排序相关状态
const sortBy = ref<'deleted_time' | 'title' | 'type'>('deleted_time')
const sortOrder = ref<'asc' | 'desc'>('desc')

// 排序函数
const sortItems = (items: any[]) => {
  return [...items].sort((a, b) => {
    let aValue: any, bValue: any

    switch (sortBy.value) {
      case 'deleted_time':
        aValue = new Date(a.deleted_time).getTime()
        bValue = new Date(b.deleted_time).getTime()
        break
      case 'title':
        aValue = (a.title || a.name || a.scenes_title || '').toLowerCase()
        bValue = (b.title || b.name || b.scenes_title || '').toLowerCase()
        break
      case 'type':
        aValue = (a.type || 'Template' || 'Plan').toLowerCase()
        bValue = (b.type || 'Template' || 'Plan').toLowerCase()
        break
      default:
        return 0
    }

    if (sortOrder.value === 'asc') {
      return aValue > bValue ? 1 : -1
    } else {
      return aValue < bValue ? 1 : -1
    }
  })
}

// 计算属性：排序后的项目
const sortedProjects = computed(() => sortItems(deletedProjects.value))
const sortedTemplates = computed(() => sortItems(deletedTemplates.value))
const sortedPlans = computed(() => sortItems(deletedPlans.value))

// 切换排序
const toggleSort = (field: 'deleted_time' | 'title' | 'type') => {
  if (sortBy.value === field) {
    sortOrder.value = sortOrder.value === 'asc' ? 'desc' : 'asc'
  } else {
    sortBy.value = field
    sortOrder.value = 'desc'
  }
}

// 通用日期格式化
const fmt = (v: any) => {
  if (!v) return ''
  const d = new Date(v)
  if (isNaN(d.getTime())) return String(v)
  return d.toLocaleString(undefined, {
    month: 'numeric',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit'
  })
}

// 将后端返回的类型名规范成样式类
const typeClass = (t: any) => {
  if (!t) return ''
  const s = String(t).toLowerCase()
  if (s === 'poster') return 'posters'
  return s
}

// 获取已删除的模板
const fetchDeletedTemplates = async () => {
  if (!user.value?.user_id) return

  try {
    const res = await get(`/slens/api/users/${user.value.user_id}/templates/deleted`)
    if (res && res.code === 200) {
      deletedTemplates.value = res.data || []
    } else {
      ElMessage.error(res?.message || 'Failed to fetch deleted templates')
    }
  } catch (error) {
    console.error('Failed to fetch deleted templates:', error)
    ElMessage.error('Failed to fetch deleted templates')
  }
}

// 获取已删除的拍摄计划
const fetchDeletedPlans = async () => {
  if (!user.value?.user_id) return

  try {
    const res = await get(`/slens/api/users/${user.value.user_id}/plans/deleted`)
    if (res && res.code === 200) {
      deletedPlans.value = res.data || []
    } else {
      ElMessage.error(res?.message || 'Failed to fetch deleted plans')
    }
  } catch (error) {
    console.error('Failed to fetch deleted plans:', error)
    ElMessage.error('Failed to fetch deleted plans')
  }
}

// 获取已删除的项目
const fetchDeletedProjects = async () => {
  if (!user.value?.user_id) return

  try {
    const res = await get(`/slens/api/users/${user.value.user_id}/projects/deleted`)
    if (res && res.code === 200) {
      deletedProjects.value = res.data || []
    } else {
      ElMessage.error(res?.message || 'Failed to fetch deleted projects')
    }
  } catch (error) {
    console.error('Failed to fetch deleted projects:', error)
    ElMessage.error('Failed to fetch deleted projects')
  }
}

// 处理下拉菜单命令
const handleCommand = (command: string, item: any, type: string = 'project') => {
  if (command === 'restore') {
    if (type === 'project') {
      restoreProject(item)
    } else if (type === 'template') {
      restoreTemplate(item)
    } else if (type === 'plan') {
      restorePlan(item)
    }
  } else if (command === 'permanent_delete') {
    if (type === 'project') {
      permanentDeleteProject(item)
    } else if (type === 'template') {
      permanentDeleteTemplate(item)
    } else if (type === 'plan') {
      permanentDeletePlan(item)
    }
  }
}

// 恢复项目
const restoreProject = async (project: any) => {
  try {
    await ElMessageBox.confirm(
      `Are you sure you want to restore "${project.title}"?`,
      'Restore Project',
      {
        confirmButtonText: 'Restore',
        cancelButtonText: 'Cancel',
        type: 'info',
      }
    )

    const res = await patch(`/slens/api/projects/${project.id}`)
    if (res && res.code === 200) {
      ElMessage.success('Project restored successfully!')
      // 从已删除列表中移除
      const index = deletedProjects.value.findIndex(p => p.id === project.id)
      if (index !== -1) {
        deletedProjects.value.splice(index, 1)
      }

      // 通知主页更新项目列表
      if (typeof window !== 'undefined') {
        window.dispatchEvent(new CustomEvent('slens:data:changed', {
          detail: {entity: 'project', action: 'restore', id: project.id}
        }))
      }
    } else {
      ElMessage.error(res?.message || 'Failed to restore project')
    }
  } catch (error) {
    if (error !== 'cancel') {
      console.error('Failed to restore project:', error)
      ElMessage.error('Failed to restore project')
    }
  }
}

// 永久删除项目
const permanentDeleteProject = async (project: any) => {
  try {
    await ElMessageBox.confirm(
      `Are you sure you want to permanently delete "${project.title}"? This action cannot be undone!`,
      'Permanently Delete Project',
      {
        confirmButtonText: 'Delete Forever',
        cancelButtonText: 'Cancel',
        type: 'error',
        confirmButtonClass: 'el-button--danger',
      }
    )

    const res = await del(`/slens/api/projects/${project.id}/permanent`)
    if (res && res.code === 200) {
      ElMessage.success('Project permanently deleted!')
      // 从已删除列表中移除
      const index = deletedProjects.value.findIndex(p => p.id === project.id)
      if (index !== -1) {
        deletedProjects.value.splice(index, 1)
      }
    } else {
      ElMessage.error(res?.message || 'Failed to permanently delete project')
    }
  } catch (error) {
    if (error !== 'cancel') {
      console.error('Failed to permanently delete project:', error)
      ElMessage.error('Failed to permanently delete project')
    }
  }
}

// 恢复模板
const restoreTemplate = async (template: any) => {
  try {
    await ElMessageBox.confirm(
      `Are you sure you want to restore "${template.name}"?`,
      'Restore Template',
      {
        confirmButtonText: 'Restore',
        cancelButtonText: 'Cancel',
        type: 'info',
      }
    )

    const res = await patch(`/slens/api/templates/${template.id}/restore`)
    if (res && res.code === 200) {
      ElMessage.success('Template restored successfully!')
      // 从已删除列表中移除
      const index = deletedTemplates.value.findIndex(t => t.id === template.id)
      if (index !== -1) {
        deletedTemplates.value.splice(index, 1)
      }

      // 通知模板页面更新模板列表
      if (typeof window !== 'undefined') {
        window.dispatchEvent(new CustomEvent('slens:data:changed', {
          detail: {entity: 'template', action: 'restore', id: template.id}
        }))
      }
    } else {
      ElMessage.error(res?.message || 'Failed to restore template')
    }
  } catch (error) {
    if (error !== 'cancel') {
      console.error('Failed to restore template:', error)
      ElMessage.error('Failed to restore template')
    }
  }
}

// 永久删除模板
const permanentDeleteTemplate = async (template: any) => {
  try {
    await ElMessageBox.confirm(
      `Are you sure you want to permanently delete "${template.name}"? This action cannot be undone.`,
      'Delete Forever',
      {
        confirmButtonText: 'Delete Forever',
        cancelButtonText: 'Cancel',
        type: 'warning',
        confirmButtonClass: 'el-button--danger',
      }
    )

    const res = await del(`/slens/api/templates/${template.id}/permanent`)
    if (res && res.code === 200) {
      ElMessage.success('Template permanently deleted!')
      // 从已删除列表中移除
      const index = deletedTemplates.value.findIndex(t => t.id === template.id)
      if (index !== -1) {
        deletedTemplates.value.splice(index, 1)
      }
    } else {
      ElMessage.error(res?.message || 'Failed to permanently delete template')
    }
  } catch (error) {
    if (error !== 'cancel') {
      console.error('Failed to permanently delete template:', error)
      ElMessage.error('Failed to permanently delete template')
    }
  }
}

// 恢复拍摄计划
const restorePlan = async (plan: any) => {
  try {
    await ElMessageBox.confirm(
      `Are you sure you want to restore "${plan.scenes_title || plan.title}"?`,
      'Restore Plan',
      {
        confirmButtonText: 'Restore',
        cancelButtonText: 'Cancel',
        type: 'info',
      }
    )

    const res = await patch(`/slens/api/plans/${plan.id}/restore`)
    if (res && res.code === 200) {
      ElMessage.success('Plan restored successfully!')
      // 从已删除列表中移除
      const index = deletedPlans.value.findIndex(p => p.id === plan.id)
      if (index !== -1) {
        deletedPlans.value.splice(index, 1)
      }

      // 通知项目页面更新拍摄计划列表
      if (typeof window !== 'undefined') {
        window.dispatchEvent(new CustomEvent('slens:data:changed', {
          detail: {entity: 'plan', action: 'restore', id: plan.id}
        }))
      }
    } else {
      ElMessage.error(res?.message || 'Failed to restore plan')
    }
  } catch (error) {
    if (error !== 'cancel') {
      console.error('Failed to restore plan:', error)
      ElMessage.error('Failed to restore plan')
    }
  }
}

// 永久删除拍摄计划
const permanentDeletePlan = async (plan: any) => {
  try {
    await ElMessageBox.confirm(
      `Are you sure you want to permanently delete "${plan.scenes_title || plan.title}"? This action cannot be undone.`,
      'Delete Forever',
      {
        confirmButtonText: 'Delete Forever',
        cancelButtonText: 'Cancel',
        type: 'warning',
        confirmButtonClass: 'el-button--danger',
      }
    )

    const res = await del(`/slens/api/plans/${plan.id}/permanent`)
    if (res && res.code === 200) {
      ElMessage.success('Plan permanently deleted!')
      // 从已删除列表中移除
      const index = deletedPlans.value.findIndex(p => p.id === plan.id)
      if (index !== -1) {
        deletedPlans.value.splice(index, 1)
      }
    } else {
      ElMessage.error(res?.message || 'Failed to permanently delete plan')
    }
  } catch (error) {
    if (error !== 'cancel') {
      console.error('Failed to permanently delete plan:', error)
      ElMessage.error('Failed to permanently delete plan')
    }
  }
}

// 获取用户信息
const getUserInfo = async () => {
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

onMounted(async () => {
  await getUserInfo()
  if (user.value?.user_id) {
    loading.value = true
    try {
      await Promise.all([
        fetchDeletedProjects(),
        fetchDeletedTemplates(),
        fetchDeletedPlans()
      ])
    } finally {
      loading.value = false
    }
  }

  // 监听项目删除事件
  if (typeof window !== 'undefined') {
    window.addEventListener('trash:project:deleted', handleProjectDeleted)
  }
})

// 清理事件监听
onUnmounted(() => {
  if (typeof window !== 'undefined') {
    window.removeEventListener('trash:project:deleted', handleProjectDeleted)
  }
})

// 处理项目删除事件
const handleProjectDeleted = (event: any) => {
  const project = event.detail.project
  // 将新删除的项目添加到列表顶部
  deletedProjects.value.unshift({
    ...project,
    is_deleted: true,
    deleted_time: new Date().toISOString()
  })
}
</script>

<template>
  <div class="trash_main_content">
    <div class="trash_head" aria-label="Process navigation">
      <div class="card_head_left">
        <b class="content_title" style="font-size: 23px">Trash Box</b>

        <el-popover
          class="box-item"
          title="About Trash Box"
          content="Think of this as your recycle bin. Deleted projects, templates, and plans are stored here until you decide to restore them or clear them forever."
          placement="top-start"
          :width="360"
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
      </div>

      <!-- 排序按钮 -->
      <div class="sort_controls">
        <el-popover
          placement="bottom-end"
          :width="200"
          trigger="click"
        >
          <template #reference>
            <button class="sort_button" type="button">
                     <span v-if="sortOrder === 'desc'">
                       <!-- Descending: recent first -->
                       <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"
                            fill="currentColor" width="20" height="20">
                         <path fill-rule="evenodd"
                               d="M2.25 4.5A.75.75 0 0 1 3 3.75h14.25a.75.75 0 0 1 0 1.5H3a.75.75 0 0 1-.75-.75Zm0 4.5A.75.75 0 0 1 3 8.25h9.75a.75.75 0 0 1 0 1.5H3A.75.75 0 0 1 2.25 9Zm15-.75A.75.75 0 0 1 18 9v10.19l2.47-2.47a.75.75 0 1 1 1.06 1.06l-3.75 3.75a.75.75 0 0 1-1.06 0l-3.75-3.75a.75.75 0 1 1 1.06-1.06l2.47 2.47V9a.75.75 0 0 1 .75-.75Zm-15 5.25a.75.75 0 0 1 .75-.75h9.75a.75.75 0 0 1 0 1.5H3a.75.75 0 0 1-.75-.75Z"
                               clip-rule="evenodd"/>
                       </svg>
                     </span>
              <span v-else>
                       <!-- Ascending: older first -->
                       <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"
                            fill="currentColor" width="20" height="20">
                         <path fill-rule="evenodd"
                               d="M2.25 4.5A.75.75 0 0 1 3 3.75h14.25a.75.75 0 0 1 0 1.5H3a.75.75 0 0 1-.75-.75Zm14.47 3.97a.75.75 0 0 1 1.06 0l3.75 3.75a.75.75 0 1 1-1.06 1.06L18 10.81V21a.75.75 0 0 1-1.5 0V10.81l-2.47 2.47a.75.75 0 1 1-1.06-1.06l3.75-3.75ZM2.25 9A.75.75 0 0 1 3 8.25h9.75a.75.75 0 0 1 0 1.5H3A.75.75 0 0 1 2.25 9Zm0 4.5a.75.75 0 0 1 .75-.75h5.25a.75.75 0 0 1 0 1.5H3a.75.75 0 0 1-.75-.75Z"
                               clip-rule="evenodd"/>
                       </svg>
                     </span>
            </button>
          </template>

          <div class="sort_popover_content">
            <div class="sort_title">Sort</div>
            <div class="sort_options">
              <div
                class="sort_option"
                :class="{ 'active': sortBy === 'deleted_time' }"
                @click="toggleSort('deleted_time')"
              >
                <span>Deleted Time</span>
                <span v-if="sortBy === 'deleted_time'" class="sort_indicator">
                         {{ sortOrder === 'desc' ? '↓' : '↑' }}
                       </span>
              </div>
              <div
                class="sort_option"
                :class="{ 'active': sortBy === 'title' }"
                @click="toggleSort('title')"
              >
                <span>Title</span>
                <span v-if="sortBy === 'title'" class="sort_indicator">
                         {{ sortOrder === 'desc' ? '↓' : '↑' }}
                       </span>
              </div>
              <div
                class="sort_option"
                :class="{ 'active': sortBy === 'type' }"
                @click="toggleSort('type')"
              >
                <span>Type</span>
                <span v-if="sortBy === 'type'" class="sort_indicator">
                         {{ sortOrder === 'desc' ? '↓' : '↑' }}
                       </span>
              </div>
            </div>
          </div>
        </el-popover>
      </div>
    </div>

    <div class="trash_design">
      <!-- 加载状态 -->
      <div v-if="loading" class="loading-state">
        <div class="loading-spinner">
          <div class="spinner"></div>
          <p>Loading deleted projects...</p>
        </div>
      </div>

      <!-- 已删除项目列表 -->
      <div
        v-else-if="deletedProjects.length > 0 || deletedTemplates.length > 0 || deletedPlans.length > 0"
        class="trash_list">
        <ul class="content_list">
          <li v-for="project in sortedProjects" :key="project.id" class="list_item">
            <div class="project_img" style="margin-right: 1vh">
              <div v-if="project.img">
                <img :src="project.img" alt="Cover"/>
              </div>
              <span v-else>
                <img src="../../../public/icon.jpg" alt="Cover"/>
              </span>
            </div>
            <div class="project_row">
              <div class="project_title">{{ project.title }}</div>
              <div class="project_dates">
                <span>Deleted: {{ fmt(project.deleted_time) }}</span>
              </div>
            </div>
            <div class="content_right">
              <div class="content_right_part">
                <div class="item_type" :class="typeClass(project.type)">{{ project.type }}</div>
              </div>
              <el-dropdown trigger="click"
                           @command="(command: string) => handleCommand(command, project)">
                <button class="option_button" type="button" @click.stop>
                  <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor"
                       class="size-6">
                    <path fill-rule="evenodd"
                          d="M4.5 12a1.5 1.5 0 1 1 3 0 1.5 1.5 0 0 1-3 0Zm6 0a1.5 1.5 0 1 1 3 0 1.5 1.5 0 0 1-3 0Zm6 0a1.5 1.5 0 1 1 3 0 1.5 1.5 0 0 1-3 0Z"
                          clip-rule="evenodd"/>
                  </svg>
                </button>
                <template #dropdown>
                  <el-dropdown-menu>
                    <el-dropdown-item command="restore">
                      <el-icon>
                        <RefreshLeft/>
                      </el-icon>
                      <span>Restore</span>
                    </el-dropdown-item>
                    <el-dropdown-item command="permanent_delete" divided>
                      <el-icon>
                        <Delete/>
                      </el-icon>
                      <span>Delete Forever</span>
                    </el-dropdown-item>
                  </el-dropdown-menu>
                </template>
              </el-dropdown>
            </div>
          </li>
        </ul>

        <!-- 模板列表 -->
        <div v-if="deletedTemplates.length > 0" class="trash_section">
          <h3 class="section_title">Templates</h3>
          <ul class="content_list">
            <li v-for="template in sortedTemplates" :key="template.id" class="list_item">
              <div class="project_img" style="margin-right: 1vh">
                <span>
                  <img src="../../../public/icon.jpg" alt="Template"/>
                </span>
              </div>
              <div class="project_row">
                <div class="project_title">{{ template.name }}</div>
                <div class="project_dates">
                  <span>Deleted: {{ fmt(template.deleted_time) }}</span>
                </div>
              </div>
              <div class="content_right">
                <div class="content_right_part">
                  <div class="item_type template">Template</div>
                </div>
                <el-dropdown trigger="click"
                             @command="(command: string) => handleCommand(command, template, 'template')">
                  <button class="option_button" type="button" @click.stop>
                    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor"
                         class="size-6">
                      <path fill-rule="evenodd"
                            d="M4.5 12a1.5 1.5 0 1 1 3 0 1.5 1.5 0 0 1-3 0Zm6 0a1.5 1.5 0 1 1 3 0 1.5 1.5 0 0 1-3 0Zm6 0a1.5 1.5 0 1 1 3 0 1.5 1.5 0 0 1-3 0Z"
                            clip-rule="evenodd"/>
                    </svg>
                  </button>
                  <template #dropdown>
                    <el-dropdown-menu>
                      <el-dropdown-item command="restore">
                        <el-icon>
                          <RefreshLeft/>
                        </el-icon>
                        <span>Restore</span>
                      </el-dropdown-item>
                      <el-dropdown-item command="permanent_delete" divided>
                        <el-icon>
                          <Delete/>
                        </el-icon>
                        <span>Delete Forever</span>
                      </el-dropdown-item>
                    </el-dropdown-menu>
                  </template>
                </el-dropdown>
              </div>
            </li>
          </ul>
        </div>

        <!-- 拍摄计划列表 -->
        <div v-if="deletedPlans.length > 0" class="trash_section">
          <h3 class="section_title">Shooting Plans</h3>
          <ul class="content_list">
            <li v-for="plan in sortedPlans" :key="plan.id" class="list_item">
              <div class="project_img" style="margin-right: 1vh">
                <span>
                  <img src="../../../public/icon.jpg" alt="Plan"/>
                </span>
              </div>
              <div class="project_row">
                <div class="project_title">{{ plan.scenes_title || plan.title }}</div>
                <div class="project_dates">
                  <span>Deleted: {{ fmt(plan.deleted_time) }}</span>
                </div>
              </div>
              <div class="content_right">
                <div class="content_right_part">
                  <div class="item_type plan">Plan</div>
                </div>
                <el-dropdown trigger="click"
                             @command="(command: string) => handleCommand(command, plan, 'plan')">
                  <button class="option_button" type="button" @click.stop>
                    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor"
                         class="size-6">
                      <path fill-rule="evenodd"
                            d="M4.5 12a1.5 1.5 0 1 1 3 0 1.5 1.5 0 0 1-3 0Zm6 0a1.5 1.5 0 1 1 3 0 1.5 1.5 0 0 1-3 0Zm6 0a1.5 1.5 0 1 1 3 0 1.5 1.5 0 0 1-3 0Z"
                            clip-rule="evenodd"/>
                    </svg>
                  </button>
                  <template #dropdown>
                    <el-dropdown-menu>
                      <el-dropdown-item command="restore">
                        <el-icon>
                          <RefreshLeft/>
                        </el-icon>
                        <span>Restore</span>
                      </el-dropdown-item>
                      <el-dropdown-item command="permanent_delete" divided>
                        <el-icon>
                          <Delete/>
                        </el-icon>
                        <span>Delete Forever</span>
                      </el-dropdown-item>
                    </el-dropdown-menu>
                  </template>
                </el-dropdown>
              </div>
            </li>
          </ul>
        </div>
      </div>

      <!-- 空状态 -->
      <div v-else class="empty-state">
        <el-empty description="No deleted items found">
          <template #image>
            <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24"
                 stroke-width="1.5" stroke="currentColor" class="size-16">
              <path stroke-linecap="round" stroke-linejoin="round"
                    d="m14.74 9-.346 9m-4.788 0L9.26 9m9.968-3.21c.342.052.682.107 1.022.166m-1.022-.165L18.16 19.673a2.25 2.25 0 0 1-2.244 2.077H8.084a2.25 2.25 0 0 1-2.244-2.077L4.772 5.79m14.456 0a48.108 48.108 0 0 0-3.478-.397m-12 .562c.34-.059.68-.114 1.022-.165m0 0a48.11 48.11 0 0 1 3.478-.397m7.5 0v-.916c0-1.18-.91-2.164-2.09-2.201a51.964 51.964 0 0 0-3.32 0c-1.18.037-2.09 1.022-2.09 2.201v.916m7.5 0a48.667 48.667 0 0 0-7.5 0"/>
            </svg>
          </template>
        </el-empty>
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

.trash_design {
  flex: 1;
  padding: 2vh;
  margin: 0;
  overflow-y: auto;
}

.trash_list {
  height: 100%;
  padding: 0;
  margin: 0;
}

.content_list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 1vh;
}

.list_item {
  width: 100%;
  display: grid;
  grid-template-columns: auto 1fr max-content;
  align-items: center;
  column-gap: 1vh;
  row-gap: 0.5vh;
  border-radius: 1vh;
  padding: 1.5vh;
  background: #f8f9fa;
  border: 1px solid #e9ecef;
  box-sizing: border-box;
}

.list_item:hover {
  background: #e9ecef;
  border-color: #dee2e6;
}

.project_img img {
  width: 3vh;
  height: 3vh;
  border-radius: 0.5vh;
  box-shadow: 0.2vh 0.2vh 0.4vh rgba(0, 0, 0, 0.2);
}

.project_row {
  font-size: 1.3vh;
  min-width: 0;
}

.project_title {
  color: #333;
  font-size: 1.6vh;
  font-weight: 500;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  margin-bottom: 0.4vh;
}

.project_dates {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 0.4vh;
  white-space: nowrap;
  font-size: 1.2vh;
  color: #666;
}

.content_right {
  display: flex;
  align-items: center;
  justify-content: flex-start;
  gap: 1vh;
  flex-shrink: 0;
}

.content_right_part {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100px;
  flex: 0 0 100px;
  text-align: center;
  margin-left: 0;
}

.item_type {
  display: inline-block;
  color: white;
  font-weight: bold;
  border-radius: 5px;
  padding: 2px 6px;
  font-size: 11px;
  margin: 0 1vh;
  white-space: nowrap;
}

.item_type.storyboard {
  background-color: #f59fc2;
  color: white;
}

.item_type.script {
  background-color: #ffe17a;
  color: white;
}

.item_type.posters {
  background-color: #a78bfa;
  color: white;
}

.item_type.illustration {
  background-color: #60a5fa;
  color: white;
}

.option_button {
  display: flex;
  align-items: center;
  border-radius: 20px;
  border: none;
  padding: 1px;
  background-color: transparent;
  cursor: pointer;
}

.option_button:hover {
  color: white;
  background-color: #f59fc2;
}

.option_button svg {
  width: 23px;
  height: 23px;
}

.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 50vh;
  color: #9aa0a6;
}

.loading-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 50vh;
}

.loading-spinner {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 1rem;
}

.spinner {
  width: 40px;
  height: 40px;
  border: 4px solid #f3f3f3;
  border-top: 4px solid #f59fc2;
  border-radius: 50%;
  animation: spin 1s linear infinite;
}

@keyframes spin {
  0% {
    transform: rotate(0deg);
  }
  100% {
    transform: rotate(360deg);
  }
}

.loading-spinner p {
  color: #666;
  font-size: 14px;
  margin: 0;
}

.size-16 {
  width: 4rem;
  height: 4rem;
}

.size-6 {
  width: 1.5rem;
  height: 1.5rem;
}

@media (max-width: 640px) {
  .list_item {
    grid-template-columns: auto 1fr;
  }

  .content_right {
    grid-column: 2 / -1;
    justify-content: flex-start;
    margin-left: 0;
  }

  .content_right_part {
    width: auto;
    flex: 0 0 auto;
    justify-content: flex-start;
  }
}

.trash_main_content {
  min-height: 100%;
  background: #f5f6f8;
  border-radius: 15px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
  overflow: hidden; /* clip inner corners to match parent radius */
  display: flex; /* create column layout for header/body/footer */
  flex-direction: column;
}

.trash_head {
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

.trash_section {
  margin-bottom: 2vh;
}

.trash_section:last-child {
  margin-bottom: 0;
}

.section_title {
  font-size: 18px;
  font-weight: 600;
  color: #202124;
  margin-bottom: 1vh;
  padding-bottom: 0.5vh;
  border-bottom: 1px solid #e8eaed;
}

.item_type.template {
  background-color: #e3f2fd;
  color: #1976d2;
}

.item_type.plan {
  background-color: #f3e5f5;
  color: #7b1fa2;
}

.sort_controls {
  display: flex;
  align-items: center;
  gap: 1vh;
}

.sort_button {
  display: flex;
  align-items: center;
  gap: 0.5vh;
  padding: 0.8vh 1.2vh;
  border: 1px solid #dcdfe6;
  border-radius: 5px;
  background: #f5f7fa;
  color: #606266;
  font-size: 1.4vh;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s ease;
}

.sort_button:hover {
  background: #ecf5ff;
  border-color: #b3d8ff;
  color: #409eff;
}

.sort_button:active {
  background: #d9ecff;
  border-color: #409eff;
}

.sort_popover_content {
  padding: 0;
}

.sort_title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  padding: 12px 16px 8px;
  border-bottom: 1px solid #ebeef5;
  margin-bottom: 4px;
}

.sort_options {
  padding: 4px 0;
}

.sort_option {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 16px;
  cursor: pointer;
  transition: background-color 0.2s ease;
  font-size: 14px;
  color: #606266;
}

.sort_option:hover {
  background-color: #f5f7fa;
}

.sort_option.active {
  background-color: #ecf5ff;
  color: #409eff;
}

.sort_indicator {
  font-weight: bold;
  color: #409eff;
  font-size: 12px;
}

</style>
