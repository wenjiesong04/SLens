<script setup lang="ts">
import { useRouter } from 'vue-router'
import { get } from '@/utils/http'
import { ref, computed, onMounted } from "vue"
import { useTemplatesStore } from '@/stores/templates'
import { useUserStore } from '@/stores/user'
import { ElMessage } from 'element-plus'

const router = useRouter()
const user = ref<any>(null)
const userStore = useUserStore()
const open = ref(true)
const userInfoLoading = ref(false)

const toggleSortDirection = () => {
  open.value = !open.value
}

// 处理Trash Box点击
const handleTrashBoxClick = () => {
  router.push('/trash')
}

// 通用日期格式化
const fmt = (v: any) => {
  if (!v) return ''
  const d = new Date(v)
  if (isNaN(d.getTime())) return String(v)
  return d.toLocaleString(undefined, { month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit' })
}

// 将后端返回的类型名规范成样式类
const typeClass = (t: any) => {
  if (!t) return ''
  const s = String(t).toLowerCase()
  if (s === 'poster') return 'posters'
  return s
}

const templatesStore = useTemplatesStore()

// 根据 open（true=降序，false=升序）排序
const sortedTemplates = computed(() => {
  const arr = [...templatesStore.allTemplates]
  const getTime = (t: any) => {
    const time = t?.updated_at || t?.created_at
    const d = time ? new Date(time) : null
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

    // 如果用户发生变化，重新获取模板数据
    if (userIdChanged) {
      await templatesStore.initializeUserTemplates(userStore.getCurrentUserId()?.toString() || '')
    }
  } catch (error) {
    console.error('Failed to get user info:', error)
    await router.push('/login')
  } finally {
    userInfoLoading.value = false
  }
}

// 模态框状态
const showCreateModal = ref(false)
const newTemplateName = ref('')
const showDeleteModal = ref(false)
const templateToDelete = ref<any>(null)

// 创建新模板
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
    // 使用后端API创建模板
    const { createTemplate } = await import('@/api/templates')
      const templateData = {
        name: newTemplateName.value.trim(),
        description: 'A custom template for my projects'
      }

    const response = await createTemplate(templateData)
    if (response.code === 201) {
      showCreateModal.value = false
      newTemplateName.value = ''
      ElMessage.success(`Template "${newTemplateName.value}" created successfully!`)
      // 重新加载模板列表
      await templatesStore.initializeUserTemplates(userStore.getCurrentUserId()?.toString() || '')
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

// 选择模板
const selectTemplate = (templateId: string) => {
  templatesStore.selectTemplate(templateId)
}

// 删除模板
const deleteTemplate = (template: any, event: Event) => {
  event.stopPropagation() // 阻止事件冒泡，避免触发模板选择

  if (template.isDefault) {
    ElMessage.error('Cannot delete the Default template!')
    return
  }

  templateToDelete.value = template
  showDeleteModal.value = true
}

// 确认删除模板
const confirmDeleteTemplate = async () => {
  if (!templateToDelete.value) return

  try {
    // 使用后端API删除模板
    const { deleteTemplate } = await import('@/api/templates')
    const response = await deleteTemplate(parseInt(templateToDelete.value.id))
    
    if (response.code === 200) {
      showDeleteModal.value = false
      templateToDelete.value = null
      ElMessage.success('Template deleted successfully!')
      // 重新加载模板列表
      await templatesStore.initializeUserTemplates(userStore.getCurrentUserId()?.toString() || '')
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

onMounted(async () => {
  await getUserInfo()
  if (user.value?.user_id) {
    await templatesStore.initializeUserTemplates(userStore.getCurrentUserId()?.toString() || '')
  }
  // 监听跨标签页的变更（同域）
  userStore.setupStorageListener()
})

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
      <span style="cursor: default">My Templates</span>
      <button type="button" class="add_templates" @click="createNewTemplate" title="New Template">
        <span>
          <!-- Descending: recent first -->
          <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20" fill="currentColor" class="add_templates">
            <path d="M10.75 4.75a.75.75 0 0 0-1.5 0v4.5h-4.5a.75.75 0 0 0 0 1.5h4.5v4.5a.75.75 0 0 0 1.5 0v-4.5h4.5a.75.75 0 0 0 0-1.5h-4.5v-4.5Z" />
          </svg>
        </span>
      </button>
    </div>
  </div>

  <div class="content">
    <ul class="content_list">

      <li v-for="template in sortedTemplates" :key="template.id" class="list_item"
          :class="{ 'selected': template.id === templatesStore.currentTemplate }"
          @click="selectTemplate(template.id)">
        <div class="project_img" style="margin-right: 1vh">
          <span>
            <img src="../../../public/icon.jpg" alt="Cover"/>
          </span>
        </div>
        <div class="project_row">
          <div class="project_title">{{ template.name }}</div>
          <div class="project_dates">
            <span>{{ fmt(template.updated_at || template.created_at) }}</span>
          </div>
        </div>
        <div class="content_right">
          <div class="content_right_part">
            <div class="item_type" :class="template.isDefault ? 'default' : 'custom'">
              {{ template.isDefault ? 'Default' : 'Custom' }}
            </div>
          </div>
          <button class="option_button" type="button" @click="deleteTemplate(template, $event)">
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="currentColor" class="delete_template" >
              <path fill-rule="evenodd" d="M5 3.25V4H2.75a.75.75 0 0 0 0 1.5h.3l.815 8.15A1.5 1.5 0 0 0 5.357 15h5.285a1.5 1.5 0 0 0 1.493-1.35l.815-8.15h.3a.75.75 0 0 0 0-1.5H11v-.75A2.25 2.25 0 0 0 8.75 1h-1.5A2.25 2.25 0 0 0 5 3.25Zm2.25-.75a.75.75 0 0 0-.75.75V4h3v-.75a.75.75 0 0 0-.75-.75h-1.5ZM6.05 6a.75.75 0 0 1 .787.713l.275 5.5a.75.75 0 0 1-1.498.075l-.275-5.5A.75.75 0 0 1 6.05 6Zm3.9 0a.75.75 0 0 1 .712.787l-.275 5.5a.75.75 0 0 1-1.498-.075l.275-5.5a.75.75 0 0 1 .786-.711Z" clip-rule="evenodd" />
            </svg>
          </button>
        </div>
      </li>

    </ul>
    <div v-if="Array.isArray(sortedTemplates) && sortedTemplates.length === 0" style="color:#9aa0a6;padding:16px;">
      No templates yet. Create one to see it here.
    </div>
  </div>

  <div class="trash_box" @click="handleTrashBoxClick">
    <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="size-6 svg_css" style="margin-right: 1vh">
      <path stroke-linecap="round" stroke-linejoin="round" d="m14.74 9-.346 9m-4.788 0L9.26 9m9.968-3.21c.342.052.682.107 1.022.166m-1.022-.165L18.16 19.673a2.25 2.25 0 0 1-2.244 2.077H8.084a2.25 2.25 0 0 1-2.244-2.077L4.772 5.79m14.456 0a48.108 48.108 0 0 0-3.478-.397m-12 .562c.34-.059.68-.114 1.022-.165m0 0a48.11 48.11 0 0 1 3.478-.397m7.5 0v-.916c0-1.18-.91-2.164-2.09-2.201a51.964 51.964 0 0 0-3.32 0c-1.18.037-2.09 1.022-2.09 2.201v.916m7.5 0a48.667 48.667 0 0 0-7.5 0" />
    </svg>
    Trash Box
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
        <input
          v-model="newTemplateName"
          placeholder="Enter template name"
          class="template-name-input"
          @keyup.enter="confirmCreateTemplate"
        />
      </div>
      <div class="modal-footer">
        <button @click="cancelCreateTemplate" class="cancel-button">
          Cancel
        </button>
        <button @click="confirmCreateTemplate" class="create-button">
          Create
        </button>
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
        <button @click="cancelDeleteTemplate" class="cancel-button">
          Cancel
        </button>
        <button @click="confirmDeleteTemplate" class="delete-button">
          Delete
        </button>
      </div>
    </div>
  </div>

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
  background-clip: text;
  -webkit-background-clip: text;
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
  background: linear-gradient(90deg, #f59fc2, #ffe17a) border-box;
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
  background-clip: text;
  -webkit-background-clip: text;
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
.add_templates {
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
.add_templates:hover {
  background: rgb(250, 220, 230);
}
.add_templates svg {
  width: 23px;
  height: 23px;
  margin: 0;
}

.delete_template {
  color: gray;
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
.item_type.default {
  background-color: #f59e0b;
  color: white;
}
.item_type.custom {
  background-color: #10b981;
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
  padding: 12px 16px;
  border: 2px solid #e0e0e0;
  border-radius: 8px;
  font-size: 16px;
  transition: border-color 0.2s ease;
  box-sizing: border-box;
}

.template-name-input:focus {
  outline: none;
  border-color: #f59fc2;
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
  background-color: #6c757d;
  border: none;
  color: white;
  padding: 10px 20px;
  border-radius: 8px;
  cursor: pointer;
  font-size: 14px;
  transition: background-color 0.2s ease;
}

.cancel-button:hover {
  background-color: #5a6268;
}

.create-button {
  background-color: #f59fc2;
  border: none;
  color: white;
  padding: 10px 20px;
  border-radius: 8px;
  cursor: pointer;
  font-size: 14px;
  transition: background-color 0.2s ease;
}

.create-button:hover {
  background-color: #f472b6;
}

.delete-button {
  background-color: #dc2626;
  border: none;
  color: white;
  padding: 10px 20px;
  border-radius: 8px;
  cursor: pointer;
  font-size: 14px;
  transition: background-color 0.2s ease;
}

.delete-button:hover {
  background-color: #b91c1c;
}

.modal-info {
  margin: 8px 0 0 0;
  color: #6b7280;
  font-size: 13px;
  font-weight: 500;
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
