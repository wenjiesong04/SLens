<script setup lang="ts">
import { useRouter, useRoute } from 'vue-router'
import { get, put, del } from '@/utils/http'
import { ref, computed, onMounted, onUnmounted, watch } from "vue"
import { useProjectsStore } from '@/stores/projects'
import { useUserStore } from '@/stores/user'
import { useTemplatesStore } from '@/stores/templates'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Edit, Delete } from '@element-plus/icons-vue'
import { logProjectUpdate } from '@/utils/transactionLogger'

const router = useRouter()
const route = useRoute()
const user = ref<any>(null)
const userStore = useUserStore()
const open = ref(true)
const userInfoLoading = ref(false)

const toggleSortDirection = () => {
  open.value = !open.value
}

// Handle Trash Box click
const handleTrashBoxClick = () => {
  router.push('/trash')
}

// Common date formatting
const fmt = (v: any) => {
  if (!v) return ''
  const d = new Date(v)
  if (isNaN(d.getTime())) return String(v)
  return d.toLocaleString(undefined, { month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit' })
}

// Normalize backend type names to style classes
const typeClass = (t: any) => {
  if (!t) return ''
  const s = String(t).toLowerCase()
  if (s === 'poster') return 'posters'
  return s
}

const projectsStore = useProjectsStore()
const templatesStore = useTemplatesStore()
const projects = computed(() => projectsStore.projects.filter(project => project.type !== 'Script'))

// Currently selected project
const selectedProject = ref<any>(null)

// Edit project related state
const editOpen = ref(false)
const editing = ref(false)
const editForm = ref<{ title: string; type: string; template: string }>({
  title: '',
  type: 'Storyboard',
  template: 'default',
})
const editingProject = ref<any>(null)

// Open edit dialog
const openEditDialog = (project: any) => {
  editingProject.value = project
  editForm.value = {
    title: project.title || '',
    type: project.type || 'Storyboard',
    template: project.template || 'default',
  }
  editOpen.value = true
}

// Submit edit
const submitEdit = async () => {
  if (!editingProject.value) return
  
  try {
    if (!editForm.value.title.trim()) {
      ElMessage.error('Please enter the name of the project!')
      return
    }

    editing.value = true
    const payload: any = {
      title: editForm.value.title.trim(),
    }
    
    // Only add template field when type is Storyboard
    if (editForm.value.type === 'Storyboard') {
      payload.template = editForm.value.template
    }
    
    const res = await put(`/slens/api/projects/${editingProject.value.id}`, payload)
    if (res && res.code === 200) {
      ElMessage.success('Project updated successfully!')
      
      // Update local project data
      const updates: any = {
        title: editForm.value.title.trim(),
        updated_at: new Date().toISOString(),
      }
      
      // If it's Storyboard type, also update template
      if (editForm.value.type === 'Storyboard') {
        updates.template = editForm.value.template
      }
      
      projectsStore.updateProject(editingProject.value.id, updates)
      
      // 记录操作日志
      await logProjectUpdate(editForm.value.title.trim(), editingProject.value.id)
      
      // Notify main page statistics update
      if (typeof window !== 'undefined') {
        window.dispatchEvent(new CustomEvent('slens:data:changed', {
          detail: { entity: 'project', action: 'update', id: editingProject.value.id }
        }))
      }
      
      editOpen.value = false
      editingProject.value = null
    } else {
      ElMessage.error(res?.message || 'Update failed!')
    }
  } catch (e) {
    console.error('[SLens] update project error:', e)
    ElMessage.error('Update failed!')
  } finally {
    editing.value = false
  }
}

// Delete project
const deleteProject = async (project: any) => {
  try {
    await ElMessageBox.confirm(
      `Are you sure you want to delete "${project.title}"? This action cannot be undone.`,
      'Delete Project',
      {
        confirmButtonText: 'Delete',
        cancelButtonText: 'Cancel',
        type: 'warning',
        confirmButtonClass: 'el-button--danger',
      }
    )

    const res = await del(`/slens/api/projects/${project.id}`)
    if (res && res.code === 200) {
      ElMessage.success('Project deleted successfully!')
      
      // Remove from local project list
      const projectIndex = projectsStore.projects.findIndex(p => p.id === project.id)
      if (projectIndex !== -1) {
        projectsStore.projects.splice(projectIndex, 1)
      }
      
      // Notify main page statistics update
      if (typeof window !== 'undefined') {
        window.dispatchEvent(new CustomEvent('slens:data:changed', {
          detail: { entity: 'project', action: 'delete', id: project.id }
        }))
      }
    } else {
      ElMessage.error(res?.message || 'Delete failed!')
    }
  } catch (error) {
    if (error !== 'cancel') {
      console.error('[SLens] delete project error:', error)
      ElMessage.error('Delete failed!')
    }
  }
}

// Handle project click
const handleProjectClick = (project: any) => {
  console.log('Project clicked:', project)
  
  // 防止重复选择同一个项目
  if (selectedProject.value && selectedProject.value.id === project.id) {
    console.log('Same project selected, ignoring click')
    return
  }
  
  // Set selected project
  selectedProject.value = project
  
  // 获取当前页面标签
  const currentTab = route.query.tab as string
  
  // 根据项目类型和当前页面决定跳转逻辑
  switch (project.type) {
    case 'Storyboard':
      // 如果当前在Storyboard相关页面，保持当前页面
      if (currentTab === 'board' || currentTab === 'storyboard') {
        // 发送项目选择事件，不改变页面
        if (typeof window !== 'undefined') {
          window.dispatchEvent(new CustomEvent('project:data:selected', {
            detail: { project: project }
          }))
        }
      } else {
        // 发送事件通知Project页面切换到Shooting Plan
        if (typeof window !== 'undefined') {
          window.dispatchEvent(new CustomEvent('project:switch-tab', {
            detail: { 
              project: project, 
              targetTab: 'shooting_plan' 
            }
          }))
        }
      }
      break
    case 'Script':
      // 跳转到Script页面
      router.push({ path: '/script' })
      // 发送事件通知Script页面选择项目
      if (typeof window !== 'undefined') {
        window.dispatchEvent(new CustomEvent('script:project:switch-tab', {
          detail: { project: project }
        }))
      }
      break
    default:
      console.warn('Unknown project type:', project.type)
  }
}

// 处理下拉菜单命令
const handleCommand = (command: string, project: any) => {
  if (command === 'edit') {
    openEditDialog(project)
  } else if (command === 'delete') {
    deleteProject(project)
  }
}

// 根据 open（true=降序，false=升序）排序
const sortedProjects = computed(() => {
  const arr = Array.isArray(projects.value) ? [...projects.value] : []
  const getTime = (p: any) => {
    const t = p?.fix_date || p?.date || p?.updated_at || p?.created_at
    const d = t ? new Date(t) : null
    return d && !isNaN(d.getTime()) ? d.getTime() : 0
  }
  arr.sort((a, b) => {
    const diff = getTime(b) - getTime(a)
    return open.value ? diff : -diff
  })
  return arr
})


// 用户权限显示
const permissionText = computed(() => {
  return user.value?.permissions === 1 ? 'super_account' : 'regular_account'
})

// 获取用户信息（按标签页隔离）
const getUserInfo = async () => {
  try {
    userInfoLoading.value = true
    const loaded = userStore.loadUser()
    if (!loaded) {
      await router.push('/login')
      return
    }

    // 检查用户是否发生变化
    const userIdChanged = !user.value ||
      ((user.value.id ?? user.value.user_id) !== (loaded.id ?? loaded.user_id))

    user.value = loaded

    // 获取最新点数信息
    const res = await get(`/slens/user/balance?user_id=${user.value.user_id}`)
    if (res.code === 200) {
      user.value.balance_count = res.data.balance_count
      user.value.permissions = res.data.permissions
    }

    // 如果用户发生变化，重新获取项目数据
    if (userIdChanged) {
      await projectsStore.fetchByUser(user.value.user_id)
    }
  } catch (error) {
    console.error('Failed to get user info:', error)
    await router.push('/login')
  } finally {
    userInfoLoading.value = false
  }
}

// 处理项目选择事件
const handleProjectSelect = (event: CustomEvent) => {
  const { project, targetTab } = event.detail
  console.log('Project selected:', project, 'Target tab:', targetTab)
  
  // Set selected project
  selectedProject.value = project
  
  // 发送事件给main_content组件，切换到指定标签页
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent('project:switch-tab', {
      detail: { 
        project: project, 
        targetTab: targetTab 
      }
    }))
  }
}

// 处理侧边栏项目选择事件
const handleSidebarProjectSelected = (event: Event) => {
  const customEvent = event as CustomEvent
  const { project } = customEvent.detail
  console.log('Project page: Sidebar project selected:', project)
  
  // 更新选中状态
  selectedProject.value = project
}

// 恢复项目选中状态
const restoreProjectSelection = () => {
  // 检查URL参数中的项目ID
  const urlParams = new URLSearchParams(window.location.search)
  const projectId = urlParams.get('projectId')
  
  if (projectId && projectsStore.projects.length > 0) {
    const project = projectsStore.projects.find(p => p.id == projectId)
    if (project) {
      selectedProject.value = project
      console.log('Project page: Project selected from URL:', project)
      return
    }
  }
  
  // 检查sessionStorage中的项目选择
  try {
    const savedProject = sessionStorage.getItem('shooting_plan_selected_project')
    if (savedProject) {
      const project = JSON.parse(savedProject)
      // 验证项目是否仍然存在于当前项目列表中
      const existsInList = projectsStore.projects.some(p => p.id === project.id)
      if (existsInList) {
        selectedProject.value = project
        console.log('Project page: Project restored from sessionStorage:', project)
      }
    }
  } catch (error) {
    console.error('Failed to restore project selection:', error)
  }
}

onMounted(async () => {
  await getUserInfo()
  if (user.value?.user_id) {
    await projectsStore.fetchByUser(user.value.user_id)
    
    // 项目加载完成后，尝试恢复选中状态
    restoreProjectSelection()
  }
  // 监听跨标签页的变更（同域）
  userStore.setupStorageListener()
  
  // 监听项目选择事件
  if (typeof window !== 'undefined') {
    // 移除可能有问题的事件监听器，只保留侧边栏项目选择事件
    window.addEventListener('sidebar:project:selected', handleSidebarProjectSelected)
  }
})

onUnmounted(() => {
  // 清理事件监听
  if (typeof window !== 'undefined') {
    window.removeEventListener('sidebar:project:selected', handleSidebarProjectSelected)
  }
})

// 监听路由变化，更新选中状态
watch(() => router.currentRoute.value.query.projectId, (newProjectId) => {
  if (newProjectId && projectsStore.projects.length > 0) {
    const project = projectsStore.projects.find(p => p.id == newProjectId)
    if (project) {
      selectedProject.value = project
      console.log('Project selected from route change:', project)
    }
  }
})

// 监听项目列表变化，尝试恢复选中状态
watch(() => projectsStore.projects, (newProjects) => {
  if (newProjects.length > 0 && !selectedProject.value) {
    restoreProjectSelection()
  }
}, { deep: true })

</script>

<template>
  <div class="page_content">
    <div class="header">
      <div class="logo">
        <span class="logo-text">SLens</span>
        <img src="@/assets/images/SLens_icon.jpg" alt="logo" id="slens_logo" />
      </div>
      <div class="points">
        <template v-if="userInfoLoading">
          <span style="color: #999;">Loading...</span>
        </template>
        <template v-else-if="user?.permissions === 1">
          <span id="permission">
            <span id="permission_text">Super</span>
          </span>
        </template>
        <template v-else>
          Credits:<b style="margin-left: 1vh">{{ user?.balance_count || 0 }}</b>
        </template>
      </div>
    </div>
  </div>

  <div class="content_title">
    <div class="content_1">
      <span style="cursor: default">Recently Designed</span>
        <button type="button" class="sort_button" @click="toggleSortDirection" :title="open ? 'Sort Descending' : 'Sort Ascending'">
          <span v-if="open">
            <!-- Descending: recent first -->
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor" width="20" height="20">
              <path fill-rule="evenodd" d="M2.25 4.5A.75.75 0 0 1 3 3.75h14.25a.75.75 0 0 1 0 1.5H3a.75.75 0 0 1-.75-.75Zm0 4.5A.75.75 0 0 1 3 8.25h9.75a.75.75 0 0 1 0 1.5H3A.75.75 0 0 1 2.25 9Zm15-.75A.75.75 0 0 1 18 9v10.19l2.47-2.47a.75.75 0 1 1 1.06 1.06l-3.75 3.75a.75.75 0 0 1-1.06 0l-3.75-3.75a.75.75 0 1 1 1.06-1.06l2.47 2.47V9a.75.75 0 0 1 .75-.75Zm-15 5.25a.75.75 0 0 1 .75-.75h9.75a.75.75 0 0 1 0 1.5H3a.75.75 0 0 1-.75-.75Z" clip-rule="evenodd" />
            </svg>
          </span>
          <span v-else>
            <!-- Ascending: older first -->
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor" width="20" height="20">
              <path fill-rule="evenodd" d="M2.25 4.5A.75.75 0 0 1 3 3.75h14.25a.75.75 0 0 1 0 1.5H3a.75.75 0 0 1-.75-.75Zm14.47 3.97a.75.75 0 0 1 1.06 0l3.75 3.75a.75.75 0 1 1-1.06 1.06L18 10.81V21a.75.75 0 0 1-1.5 0V10.81l-2.47 2.47a.75.75 0 1 1-1.06-1.06l3.75-3.75ZM2.25 9A.75.75 0 0 1 3 8.25h9.75a.75.75 0 0 1 0 1.5H3A.75.75 0 0 1 2.25 9Zm0 4.5a.75.75 0 0 1 .75-.75h5.25a.75.75 0 0 1 0 1.5H3a.75.75 0 0 1-.75-.75Z" clip-rule="evenodd" />
            </svg>
          </span>
        </button>
    </div>
  </div>

  <div class="content">
    <ul class="content_list">
      <li v-for="project in sortedProjects" :key="project.id" class="list_item" @click="handleProjectClick(project)" :class="{ 'selected': selectedProject?.id === project.id }">
        <div class="project_img" style="margin-right: 1vh">
          <div v-if="project.img">
            <img :src="project.img"  alt="Cover"/>
          </div>
          <span v-else>
            <img src="../../../public/icon.jpg" alt="Cover"/>
          </span>
        </div>
        <div class="project_row">
          <div class="project_title">{{ project.title }}</div>
          <div class="project_dates">
            <span>{{ fmt(project.fix_date || project.date) }}</span>
          </div>
        </div>
        <div class="content_right">
          <div class="content_right_part">
            <div class="item_type" :class="typeClass(project.type)">{{ project.type }}</div>
          </div>
          <el-dropdown trigger="click" @command="(command: string) => handleCommand(command, project)">
            <button class="option_button" type="button" @click.stop>
              <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor" class="size-6">
                <path fill-rule="evenodd" d="M4.5 12a1.5 1.5 0 1 1 3 0 1.5 1.5 0 0 1-3 0Zm6 0a1.5 1.5 0 1 1 3 0 1.5 1.5 0 0 1-3 0Zm6 0a1.5 1.5 0 1 1 3 0 1.5 1.5 0 0 1-3 0Z" clip-rule="evenodd" />
              </svg>
            </button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="edit">
                  <el-icon><Edit /></el-icon>
                  <span>Edit</span>
                </el-dropdown-item>
                <el-dropdown-item command="delete" divided>
                  <el-icon><Delete /></el-icon>
                  <span>Delete</span>
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </li>
    </ul>
    <el-empty v-if="Array.isArray(sortedProjects) && sortedProjects.length === 0" description="No projects yet. Create one to get started." />
  </div>

  <div class="trash_box" @click="handleTrashBoxClick">
    <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="size-6 svg_css" style="margin-right: 1vh">
      <path stroke-linecap="round" stroke-linejoin="round" d="m14.74 9-.346 9m-4.788 0L9.26 9m9.968-3.21c.342.052.682.107 1.022.166m-1.022-.165L18.16 19.673a2.25 2.25 0 0 1-2.244 2.077H8.084a2.25 2.25 0 0 1-2.244-2.077L4.772 5.79m14.456 0a48.108 48.108 0 0 0-3.478-.397m-12 .562c.34-.059.68-.114 1.022-.165m0 0a48.11 48.11 0 0 1 3.478-.397m7.5 0v-.916c0-1.18-.91-2.164-2.09-2.201a51.964 51.964 0 0 0-3.32 0c-1.18.037-2.09 1.022-2.09 2.201v.916m7.5 0a48.667 48.667 0 0 0-7.5 0" />
    </svg>
    Trash Box
  </div>

  <!-- 编辑项目模态框 -->
  <el-dialog v-model="editOpen" title="Edit Project" width="380px" :close-on-click-modal="false">
    <el-form label-width="90px">
      <el-form-item label="Title">
        <el-input v-model="editForm.title" placeholder="Untitled Project" maxlength="100" show-word-limit />
      </el-form-item>
      <el-form-item label="Type">
        <el-input v-model="editForm.type" readonly class="readonly-input" />
      </el-form-item>
      <el-form-item v-if="editForm.type === 'Storyboard'" label="Template">
        <el-select v-model="editForm.template" style="width: 100%" placeholder="Select template" disabled>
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
        <el-button @click="editOpen = false" :disabled="editing">Cancel</el-button>
        <el-button type="primary" @click="submitEdit" :loading="editing">Update</el-button>
      </div>
    </template>
  </el-dialog>

</template>

<style scoped>
.page_content {
  display: flex;
  flex-direction: column;
}
.header {
  display: flex;
  flex-direction: row;
  justify-content: space-between;
}
.logo {
  display: flex;
  flex-direction: row;
  justify-content: center;
}
.logo-text {
  font-size: 26px;
  font-weight: bolder;
  background: linear-gradient(90deg, #f59fc2, #ffe17a);
  -webkit-background-clip: text;
  background-clip: text;
  -webkit-text-fill-color: transparent;
  white-space: nowrap;
  cursor: default;
}
#slens_logo {
  width: 38px;
  height: 38px;
  margin-left: 1vh ;
  border-radius: 5px;
}
.points {
  display: flex;
  align-items: center;
  color: black;
  font-family: AppleMyungjo,serif;
}
#permission {
  border-radius: 20px;
  background: linear-gradient(100deg, #f59fc2, #ffe17a) border-box;
  color: white;
  background-clip: padding-box, border-box;
  -webkit-background-clip: padding-box, border-box;
  -webkit-text-fill-color: transparent;
  padding: 0 10px;
  cursor: pointer;
}
#permission_text {
  font-weight: bolder;
  background: white;
  -webkit-background-clip: text;
  background-clip: text;
  -webkit-text-fill-color: transparent;
  white-space: nowrap;
  cursor: pointer;
}

.content_title {
  display: flex;
  flex-direction: column;
  margin-top: 6vh;
  border-bottom: 1px solid var(--el-border-color);
}
.content_1 {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 1vh;
}
.sort_button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: gray;
  background: none;
  cursor: pointer;
  border: none;
  border-radius: 7px;
  padding: 0 2px;
}
.sort_button:hover {
  background: var(--el-border-color);
}
.sort_button svg {
  width: 23px;
  height: 23px;
  margin: 0;
}

.content {
  height: 73.5vh;
  margin-top: 1vh;
  overflow: auto;
  max-height: calc(100vh - 25vh);
  scrollbar-width: thin;
  scrollbar-color: #bbb #f0f0f0;
}
.content::-webkit-scrollbar {
  width: 6px;
}
.content::-webkit-scrollbar-track {
  background: #f0f0f0;
  border-radius: 4px;
}
.content::-webkit-scrollbar-thumb {
  background: #bbb;
  border-radius: 4px;
}
.content::-webkit-scrollbar-thumb:hover {
  background: #888;
}
.content_list {
  list-style: none;
  margin: 0;
  cursor: pointer;
  padding: 0;
}
.list_item {
  width: 95%;
  display: grid;
  grid-template-columns: auto 1fr max-content;
  align-items: center;
  column-gap: 12px;
  row-gap: 6px;
  border-radius: 10px;
  padding: 0 1vh 0 0.5vh;
  margin-bottom: 1vh;
}
.list_item:hover {
  background: rgb(250, 220, 230);
}
.list_item.selected {
  background: linear-gradient(90deg, #f59fc2, #ffe17a);
  color: white;
}
.list_item.selected .project_title {
  color: white;
}
.list_item.selected .project_dates {
  color: rgba(255, 255, 255, 0.8);
}

/* 只读输入框样式 */
.readonly-input :deep(.el-input__inner) {
  cursor: not-allowed !important;
}
.readonly-input :deep(.el-input__wrapper) {
  cursor: not-allowed !important;
}
.project_row {
  font-size: 13px;
  min-width: 0;
}
.project_img img{
  width: 31px;
  height: 31px;
  border-radius: 5px;
  box-shadow: 2px 2px 4px rgba(0,0,0,0.2);
}
.project_title {
  color: black;
  font-size: 16px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.project_dates {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 4px;
  white-space: nowrap;
  font-size: 12px;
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
}
.option_button:hover {
  color: white;
  background-color: #f59fc2;
}
.option_button svg{
  width: 23px;
  height: 23px;
}

.trash_box {
  min-height: 5vh;
  display: flex;
  flex-direction: row;
  justify-content: center;
  align-items: center;
  margin-top: 1vh;
  padding: 1vh;
  border-radius: 10px;
  cursor: pointer;
}
.trash_box:hover {
  background: rgb(250, 220, 230);
}
.svg_css {
  width: 25px;
  height: 25px;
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

.trash_box--active {
  background: linear-gradient(90deg, #f59fc2, #ffe17a);
  color: white;
}

.trash_box--active:hover {
  background: linear-gradient(90deg, #f59fc2, #ffe17a);
  color: white;
}
</style>
