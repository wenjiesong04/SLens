<script setup lang="ts">
import {ref, computed, watch, onMounted} from 'vue'
import {useRoute} from 'vue-router'
import {Document, Picture, Grid} from '@element-plus/icons-vue'

// 路由信息
const route = useRoute()

// 导出类型
type ExportType = 'storyboard_preview' | 'storyboard_production' | 'shooting_plan'

// 导出格式
type ExportFormat = 'pdf' | 'excel' | 'image'

// 页面状态
const exportType = ref<ExportType>('storyboard_preview')
const exportFormat = ref<ExportFormat>('pdf')

// 页面设置
const pageSettings = ref({
  orientation: 'landscape', // 默认横向
  textSize: 'medium',
  imageSize: 'medium',
  maxColumns: 14,
  navigationColor: '#f59fc2',
  logo: 'SLens'
})

// 计算属性
const pageTitle = computed(() => {
  switch (exportType.value) {
    case 'storyboard_preview':
      return 'Storyboard Preview Export'
    case 'storyboard_production':
      return 'Storyboard Production Export'
    case 'shooting_plan':
      return 'Shooting Plan Export'
    default:
      return 'Export'
  }
})

// 初始化导出类型
const initializeExportType = () => {
  const type = route.query.type as ExportType
  if (type) {
    exportType.value = type
  }
}

// 监听设置变化
watch(pageSettings, (newSettings) => {
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent('export:settingsChanged', {
      detail: newSettings
    }))
  }
}, { deep: true })

// 组件挂载时初始化
onMounted(() => {
  initializeExportType()
})

// 生成预览
const generatePreview = () => {
  // 触发父组件的预览生成
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent('export:generatePreview'))
  }
}

// 执行导出
const executeExport = () => {
  // 触发父组件的导出执行
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent('export:execute', {
      detail: {
        format: exportFormat.value,
        settings: pageSettings.value
      }
    }))
  }
}

// 初始化
initializeExportType()
</script>

<template>
  <div class="export-sidebar">
    <div class="panel-section">
      <h3>Content Selection</h3>
      <div class="content-types">
        <el-radio-group v-model="exportType" disabled>
          <el-radio value="storyboard_preview">Storyboard Preview</el-radio>
          <el-radio value="storyboard_production">Storyboard Production</el-radio>
          <el-radio value="shooting_plan">Shooting Plan</el-radio>
        </el-radio-group>
      </div>
    </div>

    <div class="panel-section">
      <h3>Export Settings</h3>
      <div class="export-formats">
        <el-select v-model="exportFormat" placeholder="Select format">
          <el-option label="PDF Document" value="pdf" :icon="Document"/>
          <el-option label="Excel Spreadsheet" value="excel" :icon="Grid"/>
          <el-option label="Image File" value="image" :icon="Picture"/>
        </el-select>
      </div>
    </div>

    <div class="panel-section">
      <h3>Page Settings</h3>
      <div class="page-settings">
        <div class="setting-item">
          <label>Paper Orientation:</label>
            <el-select v-model="pageSettings.orientation">
              <el-option label="Landscape" value="landscape"/>
              <el-option label="Portrait" value="portrait"/>
            </el-select>
        </div>

        <div class="setting-item">
          <label>Text Size:</label>
          <el-select v-model="pageSettings.textSize">
            <el-option label="Small" value="small"/>
            <el-option label="Medium" value="medium"/>
            <el-option label="Large" value="large"/>
          </el-select>
        </div>

        <div class="setting-item">
          <label>Image Size:</label>
          <el-select v-model="pageSettings.imageSize">
            <el-option label="Small" value="small"/>
            <el-option label="Medium" value="medium"/>
            <el-option label="Large" value="large"/>
          </el-select>
        </div>

        <div class="setting-item">
          <label>Max Columns:</label>
          <el-input-number 
            v-model="pageSettings.maxColumns" 
            :min="1" 
            :max="20"
            :disabled="exportType === 'storyboard_preview'"
            :placeholder="exportType === 'storyboard_preview' ? 'Not applicable' : ''"
          />
        </div>
      </div>
    </div>

    <div class="panel-actions">
      <el-button type="primary" plain class="custom-purple-button"  @click="generatePreview">
        <span class="qa_icon" aria-hidden="true">
          <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20" fill="currentColor" class="button_icon">
            <path d="M10 12.5a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5Z" />
            <path fill-rule="evenodd" d="M.664 10.59a1.651 1.651 0 0 1 0-1.186A10.004 10.004 0 0 1 10 3c4.257 0 7.893 2.66 9.336 6.41.147.381.146.804 0 1.186A10.004 10.004 0 0 1 10 17c-4.257 0-7.893-2.66-9.336-6.41ZM14 10a4 4 0 1 1-8 0 4 4 0 0 1 8 0Z" clip-rule="evenodd" />
          </svg>
        </span>
        Generate Preview
      </el-button>
      <el-button type="primary" plain class="custom-yellow-button" @click="executeExport">
        <span class="qa_icon" aria-hidden="true">
          <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="currentColor" class="button_icon">
            <path d="M8 1a.75.75 0 0 1 .75.75V5h-1.5V1.75A.75.75 0 0 1 8 1ZM7.25 5v4.44L6.03 8.22a.75.75 0 0 0-1.06 1.06l2.5 2.5a.75.75 0 0 0 1.06 0l2.5-2.5a.75.75 0 1 0-1.06-1.06L8.75 9.44V5H11a2 2 0 0 1 2 2v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2h2.25Z"/>
          </svg>
        </span>
        Export
      </el-button>
    </div>
  </div>
</template>

<style scoped>
.button_icon {
  width: 16px;
  height: 16px;
  fill: currentColor;
}
.qa_icon {
  margin-right: 0.5vh;
}

.export-sidebar {
  margin-top: 1vh;
  height: 90vh;
  background: white;
  border-radius: 8px;
  padding: 1.5rem;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
  display: flex;
  flex-direction: column;
  gap: 1.5rem;
}

.panel-section h3 {
  margin: 0 0 1rem 0;
  color: #333;
  font-size: 1.1rem;
  font-weight: 600;
}

.content-types {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.content-types :deep(.el-radio) {
  margin-right: 0;
  margin-bottom: 0.5rem;
}

.content-types :deep(.el-radio__label) {
  color: #666;
  font-size: 0.9rem;
}

.export-formats {
  width: 100%;
}

.page-settings {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.setting-item {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}
.setting-item label {
  font-size: 0.9rem;
  color: #666;
  font-weight: 500;
}

.panel-actions {
  margin-top: auto;
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}
.panel-actions .el-button {
  width: 100%;
}

.custom-yellow-button {
  background-color: #ffe17a !important;
  border-color: #ffe17a !important;
  color: #333 !important;
  border-radius: 5px !important;
  margin-left: 0 !important;
}
.custom-yellow-button:hover {
  background-color: #ffd700 !important;
  border-color: #ffd700 !important;
  color: white !important;
}
.custom-purple-button {
  background-color: #a78bfa !important;
  border-color: #a78bfa !important;
  color: #333 !important;
}
.custom-purple-button:hover {
  background-color: mediumpurple !important;
  border-color: mediumpurple !important;
  color: white !important;
}

@media (max-width: 768px) {
  .export-sidebar {
    width: 100%;
  }
}
</style>
