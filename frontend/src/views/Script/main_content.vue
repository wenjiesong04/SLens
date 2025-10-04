<script setup lang="ts">
import { ref, onMounted, onUnmounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { put, del } from '@/utils/http'
import { formatDate } from '@/utils/time'

// 当前选中的项目
const selectedProject = ref<any>(null)
const scriptContent = ref('')
const isEditing = ref(false)

// 监听项目选择事件
const handleProjectSelected = (event: CustomEvent) => {
  selectedProject.value = event.detail.project
  // 这里可以从项目数据中加载脚本内容
  scriptContent.value = selectedProject.value?.script_content || ''
  isEditing.value = false

  // 调试信息
  console.log('项目选择事件:', {
    project: selectedProject.value,
    scriptContent: scriptContent.value,
    hasScriptContent: !!selectedProject.value?.script_content
  })
}

// 开始编辑
const startEditing = () => {
  isEditing.value = true
}

// 保存脚本
const saveScript = async () => {
  if (!selectedProject.value) {
    ElMessage.warning('Please select a project first')
    return
  }

  try {
    const response = await put(`/slens/api/projects/${selectedProject.value.id}`, {
      script_content: scriptContent.value
    })

    if (response.code === 200) {
      ElMessage.success('Script saved successfully')
      isEditing.value = false

      // 更新项目数据
      if (selectedProject.value) {
        selectedProject.value.script_content = scriptContent.value
      }
    } else {
      ElMessage.error(response.message || 'Save failed')
    }
  } catch (error) {
    ElMessage.error('Save failed')
    console.error('Save script error:', error)
  }
}

// 导出脚本
const exportScript = () => {
  if (!selectedProject.value) {
    ElMessage.warning('Please select a project first')
    return
  }

  if (!scriptContent.value.trim()) {
    ElMessage.warning('No script content to export')
    return
  }

  // 使用Element Plus的选择器
  ElMessageBox({
    title: 'Export Script',
    message: 'Choose export format:',
    showCancelButton: true,
    confirmButtonText: 'PDF',
    cancelButtonText: 'TXT',
    type: 'info'
  }).then(() => {
    exportToPDF()
  }).catch((action) => {
    if (action === 'cancel') {
      exportToTXT()
    }
  })
}

// 导出为PDF
const exportToPDF = () => {
  try {
    // 创建PDF内容
    const content = `
      <html>
        <head>
          <meta charset="utf-8">
          <title>${selectedProject.value.title}</title>
          <style>
            body { font-family: 'Courier New', monospace; margin: 40px; line-height: 1.6; }
            h1 { color: #333; border-bottom: 2px solid #f59fc2; padding-bottom: 10px; }
            .script-content { white-space: pre-wrap; font-size: 14px; }
            .footer { margin-top: 40px; text-align: center; color: #666; font-size: 12px; }
          </style>
        </head>
        <body>
          <h1>${selectedProject.value.title}</h1>
          <div class="script-content">${scriptContent.value}</div>
          <div class="footer">Exported from SLens - ${formatDate(new Date())}</div>
        </body>
      </html>
    `

    // 创建新窗口并打印
    const printWindow = window.open('', '_blank')
    if (printWindow) {
      printWindow.document.write(content)
      printWindow.document.close()
      printWindow.focus()

      // 延迟执行打印，确保内容加载完成
      setTimeout(() => {
        printWindow.print()
        printWindow.close()
      }, 500)
    } else {
      ElMessage.error('Failed to open print window')
      return
    }

    ElMessage.success('PDF export initiated')
  } catch (error) {
    ElMessage.error('PDF export failed')
    console.error('PDF export error:', error)
  }
}

// 导出为TXT
const exportToTXT = () => {
  try {
    const title = selectedProject.value.title || 'Untitled Script'
    const content = `${title}\n${'='.repeat(title.length)}\n\n${scriptContent.value}\n\n---\nExported from SLens - ${formatDate(new Date())}`

    const blob = new Blob([content], { type: 'text/plain;charset=utf-8' })
    const url = URL.createObjectURL(blob)

    const link = document.createElement('a')
    link.href = url
    link.download = `${title.replace(/[^a-zA-Z0-9]/g, '_')}.txt`

    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    URL.revokeObjectURL(url)

    ElMessage.success('TXT file downloaded')
  } catch (error) {
    console.error('TXT export error:', error)
    ElMessage.error('TXT export failed')
  }
}

// 删除项目
const deleteProject = async () => {
  if (!selectedProject.value) {
    ElMessage.warning('Please select a project first')
    return
  }

  try {
    // 添加删除确认对话框
    await ElMessageBox.confirm(
      `Are you sure you want to delete project "${selectedProject.value.title}"? This action cannot be undone.`,
      'Delete Project',
      {
        confirmButtonText: 'Delete',
        cancelButtonText: 'Cancel',
        type: 'warning',
        confirmButtonClass: 'el-button--danger',
      }
    )

    const response = await del(`/slens/api/projects/${selectedProject.value.id}`)

    if (response.code === 200) {
      ElMessage.success('Project deleted successfully')
      const projectId = selectedProject.value.id
      selectedProject.value = null
      scriptContent.value = ''
      isEditing.value = false

      // 通知侧边栏刷新项目列表
      if (typeof window !== 'undefined') {
        window.dispatchEvent(new CustomEvent('script:project:deleted', {
          detail: { projectId: projectId }
        }))
      }
    } else {
      ElMessage.error(response.message || 'Delete failed')
    }
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('Delete failed')
      console.error('Delete project error:', error)
    }
  }
}

onMounted(() => {
  // 监听项目选择事件
  window.addEventListener('script:project:main-content-update', handleProjectSelected as EventListener)
})

onUnmounted(() => {
  // 清理事件监听器
  window.removeEventListener('script:project:main-content-update', handleProjectSelected as EventListener)
})
</script>

<template>
  <div class="script_main_content">
    <div class="script_head" aria-label="Process navigation">
      <div class="card_head_left">
        <!-- script Name -->
        <b class="content_title" style="font-size: 23px">Script</b>

        <el-popover
          class="box-item"
          title="About Script"
          content="This is your writing space—draft, edit, and refine your script. Save anytime, and export to PDF or TXT when you're ready."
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
      <div class="card_head_right">
         <el-button type="primary" plain class="custom-yellow-button" @click="exportScript" :disabled="!selectedProject">
          <span class="qa_icon" aria-hidden="true">
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="currentColor" class="button_icon">
              <path d="M8 1a.75.75 0 0 1 .75.75V5h-1.5V1.75A.75.75 0 0 1 8 1ZM7.25 5v4.44L6.03 8.22a.75.75 0 0 0-1.06 1.06l2.5 2.5a.75.75 0 0 0 1.06 0l2.5-2.5a.75.75 0 1 0-1.06-1.06L8.75 9.44V5H11a2 2 0 0 1 2 2v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2h2.25Z" />
            </svg>
          </span>
          Export PDF/TXT
        </el-button>
      </div>
    </div>

    <div class="script_design">
      <!-- 空状态 -->
      <div v-if="!selectedProject" class="empty-state">
        <el-empty description="Please select a Script project
         from the left sidebar to start editing" />
      </div>

      <!-- 纸张样式的内容区域 -->
      <div v-else class="paper-container">
        <div class="paper">
          <div class="paper-header">
            <h2 class="project-title">{{ selectedProject.title }}</h2>
            <div class="paper-actions">
              <el-button
                v-if="!isEditing"
                type="primary"
                size="small"
                @click="startEditing"
              >
                Edit
              </el-button>
              <el-button
                v-if="isEditing"
                size="small"
                @click="isEditing = false"
              >
                Cancel
              </el-button>
            </div>
          </div>

          <div class="paper-content">
            <!-- 只读模式 -->
            <div v-if="!isEditing" class="script-readonly" @click="startEditing">
              <pre v-if="scriptContent">{{ scriptContent }}</pre>
              <div v-else class="empty-content">
                <p>Click to start writing script...</p>
              </div>
            </div>

            <!-- 编辑模式 -->
            <div v-else class="script-editor">
              <el-input
                v-model="scriptContent"
                type="textarea"
                :rows="20"
                placeholder="Write your script here..."
                class="script-textarea"
                resize="none"
              />
            </div>
          </div>
        </div>
      </div>
    </div>

    <div class="script_footer">
      <el-button
        type="primary"
        plain
        class="custom-green-button"
        @click="saveScript"
        :disabled="!selectedProject"
      >
        <span class="qa_icon" aria-hidden="true">
          <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20" fill="currentColor" class="button_icon">
            <path fill-rule="evenodd" d="M4.25 2A2.25 2.25 0 0 0 2 4.25v11.5A2.25 2.25 0 0 0 4.25 18h11.5A2.25 2.25 0 0 0 18 15.75V4.25A2.25 2.25 0 0 0 15.75 2H4.25ZM6 13.25V3.5h8v9.75a.75.75 0 0 1-1.064.681L10 12.576l-2.936 1.355A.75.75 0 0 1 6 13.25Z" clip-rule="evenodd" />
          </svg>
        </span>
        Save
      </el-button>

      <el-button
        type="primary"
        plain
        class="custom-grey-button"
        @click="deleteProject"
        :disabled="!selectedProject"
      >
        <span class="qa_icon" aria-hidden="true">
          <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20" fill="currentColor" class="button_icon">
            <path fill-rule="evenodd" d="M8.75 1A2.75 2.75 0 0 0 6 3.75v.443c-.795.077-1.584.176-2.365.298a.75.75 0 1 0 .23 1.482l.149-.022.841 10.518A2.75 2.75 0 0 0 7.596 19h4.807a2.75 2.75 0 0 0 2.742-2.53l.841-10.52.149.023a.75.75 0 0 0 .23-1.482A41.03 41.03 0 0 0 14 4.193V3.75A2.75 2.75 0 0 0 11.25 1h-2.5ZM10 4c.84 0 1.673.025 2.5.075V3.75c0-.69-.56-1.25-1.25-1.25h-2.5c-.69 0-1.25.56-1.25 1.25v.325C8.327 4.025 9.16 4 10 4ZM8.58 7.72a.75.75 0 0 0-1.5.06l.3 7.5a.75.75 0 1 0 1.5-.06l-.3-7.5Zm4.34.06a.75.75 0 1 0-1.5-.06l-.3 7.5a.75.75 0 1 0 1.5.06l.3-7.5Z" clip-rule="evenodd" />
          </svg>
        </span>
        Delete
      </el-button>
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

.script_main_content {
  min-height: 100%;
  background: #f5f6f8;
  border-radius: 15px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
  overflow: hidden;               /* clip inner corners to match parent radius */
  display: flex;                  /* create column layout for header/body/footer */
  flex-direction: column;
}
.script_head {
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

.script_design {
  flex: 1 1 auto;                 /* fill remaining space between head and footer */
  min-height: 0;                  /* allow flex child to shrink and enable scrolling */
  padding: 2vh;
  overflow: auto;                 /* scroll the content area, keep footer fixed */
}

.script_footer {
  margin: 0;
  padding: 0.5vh 2vh;
  background-color: white;
  border-bottom-left-radius: 15px;
  border-bottom-right-radius: 15px;
  position: sticky;               /* stick to the bottom edge of the visible container */
  bottom: 0;
  z-index: 2;                     /* stay above scrolling content if overlapping */
}

.delete-column-button .delete-icon {
  width: 10px;
  height: 10px;
  color: white;
}

/* 空状态样式 */
.empty-state {
  display: flex;
  justify-content: center;
  align-items: center;
  height: 100%;
  min-height: 400px;
}

/* 纸张容器 */
.paper-container {
  display: flex;
  justify-content: center;
  padding: 20px;
  height: 100%;
  overflow-y: auto;
}

/* 纸张样式 */
.paper {
  background: white;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.1);
  border-radius: 8px;
  width: 100%;
  max-width: 800px;
  min-height: 600px;
  display: flex;
  flex-direction: column;
  position: relative;
}

/* 纸张头部 */
.paper-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 20px 30px;
  border-bottom: 1px solid #e5e7eb;
  background: #f9fafb;
  border-radius: 8px 8px 0 0;
}

.project-title {
  margin: 0;
  font-size: 24px;
  font-weight: 600;
  color: #1f2937;
}

.paper-actions {
  display: flex;
  gap: 10px;
}

/* 纸张内容区域 */
.paper-content {
  flex: 1;
  padding: 30px;
  position: relative;
}

/* 只读模式样式 */
.script-readonly {
  min-height: 500px;
  cursor: pointer;
  transition: background-color 0.2s;
}

.script-readonly:hover {
  background-color: #f9fafb;
  border-radius: 4px;
}

.script-readonly pre {
  font-family: 'Courier New', monospace;
  font-size: 14px;
  line-height: 1.6;
  color: #374151;
  white-space: pre-wrap;
  word-wrap: break-word;
  margin: 0;
}

.empty-content {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 200px;
  color: #9ca3af;
  font-style: italic;
}

.empty-content p {
  margin: 0;
  font-size: 16px;
}

/* 编辑模式样式 */
.script-editor {
  min-height: 500px;
}

.script-textarea {
  font-family: 'Courier New', monospace;
  font-size: 14px;
  line-height: 1.6;
}

.script-textarea :deep(.el-textarea__inner) {
  border: none;
  box-shadow: none;
  padding: 0;
  font-family: 'Courier New', monospace;
  font-size: 14px;
  line-height: 1.6;
  resize: none;
}

/* 纸张阴影效果 */
.paper::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: linear-gradient(90deg, transparent 0%, rgba(0,0,0,0.02) 50%, transparent 100%);
  pointer-events: none;
  border-radius: 8px;
}

/* 响应式设计 */
@media (max-width: 768px) {
  .paper-container {
    padding: 10px;
  }

  .paper-header {
    padding: 15px 20px;
    flex-direction: column;
    gap: 15px;
    align-items: flex-start;
  }

  .paper-content {
    padding: 20px;
  }

  .project-title {
    font-size: 20px;
  }
}
</style>
