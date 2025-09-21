<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Refresh,
  Delete,
  Plus,
  Edit,
  Document,
  Folder,
  VideoPlay,
  Files,
  User,
  Upload,
  Download,
  Lock,
  Unlock,
  CircleCheck,
  CircleClose,
  Warning
} from '@element-plus/icons-vue'
import { useUserStore } from '@/stores/user'
import { get, del } from '@/utils/http'

// 定义操作记录接口
interface TransactionRecord {
  id: number
  action: string
  entity_type: string
  entity_id?: number
  entity_name?: string
  details?: string
  timestamp: string
  file_size?: string
  file_type?: string
  ip_address?: string
  user_agent?: string
}

// 响应式数据
const transactionRecords = ref<TransactionRecord[]>([])
const loading = ref(false)
const sortBy = ref('timestamp')
const sortOrder = ref('desc')
const autoRefreshInterval = ref<number | null>(null)
const autoRefreshEnabled = ref(true)

// 用户 store
const userStore = useUserStore()
const user = computed(() => userStore.user)

// 排序选项
const sortOptions = [
  { label: 'Time', value: 'timestamp' },
  { label: 'Action', value: 'action' },
  { label: 'Entity Type', value: 'entity_type' }
]

const orderOptions = [
  { label: 'Newest', value: 'desc' },
  { label: 'Oldest', value: 'asc' }
]

// 操作类型映射
const actionTypeMap: Record<string, { icon: any; color: string; label: string }> = {
  create: { icon: Plus, color: '#10b981', label: 'Created' },
  update: { icon: Edit, color: '#3b82f6', label: 'Updated' },
  delete: { icon: Delete, color: '#ef4444', label: 'Deleted' },
  export: { icon: Download, color: '#8b5cf6', label: 'Exported' },
  import: { icon: Upload, color: '#f59e0b', label: 'Imported' },
  login: { icon: Unlock, color: '#10b981', label: 'Logged In' },
  logout: { icon: Lock, color: '#6b7280', label: 'Logged Out' },
  upload: { icon: Upload, color: '#06b6d4', label: 'Uploaded' },
  download: { icon: Download, color: '#06b6d4', label: 'Downloaded' },
  register: { icon: User, color: '#8b5cf6', label: 'Registered' }
}

// 实体类型映射
const entityTypeMap: Record<string, { icon: any; color: string; label: string }> = {
  project: { icon: Folder, color: '#3b82f6', label: 'Project' },
  plan: { icon: Document, color: '#10b981', label: 'Plan' },
  shot: { icon: VideoPlay, color: '#f59e0b', label: 'Shot' },
  template: { icon: Files, color: '#8b5cf6', label: 'Template' },
  script: { icon: Document, color: '#ef4444', label: 'Script' },
  user: { icon: User, color: '#06b6d4', label: 'User' },
  file: { icon: Files, color: '#6b7280', label: 'File' },
  session: { icon: Lock, color: '#10b981', label: 'Session' },
  data: { icon: Files, color: '#8b5cf6', label: 'Data' }
}

// 计算属性
const sortedRecords = computed(() => {
  const records = [...transactionRecords.value]

  records.sort((a, b) => {
    let aValue: any = a[sortBy.value as keyof TransactionRecord]
    let bValue: any = b[sortBy.value as keyof TransactionRecord]

    if (sortBy.value === 'timestamp') {
      aValue = new Date(aValue).getTime()
      bValue = new Date(bValue).getTime()
    }

    if (sortOrder.value === 'asc') {
      return aValue > bValue ? 1 : -1
    } else {
      return aValue < bValue ? 1 : -1
    }
  })

  return records
})

// 获取操作记录
const fetchTransactionRecords = async () => {
  try {
    loading.value = true
    if (!user.value?.id && !user.value?.user_id) {
      ElMessage.error('User not logged in')
      return
    }

    const userId = user.value?.id || user.value?.user_id
    const response = await get(`/slens/transaction_journal/${userId}`)

    if (response && response.code === 200) {
      transactionRecords.value = response.data || []
    } else {
      ElMessage.error('Failed to fetch transaction records')
    }
  } catch (error) {
    console.error('Error fetching transaction records:', error)
    ElMessage.error('Failed to fetch transaction records')
  } finally {
    loading.value = false
  }
}

// 删除单条记录
const deleteRecord = async (record: any) => {
  try {
    await ElMessageBox.confirm(
      'Are you sure you want to delete this transaction record?',
      'Delete Record',
      {
        confirmButtonText: 'Delete',
        cancelButtonText: 'Cancel',
        type: 'warning',
      }
    )

    const response = await del(`/slens/transaction_journal/${record.id}`)
    if (response && response.code === 200) {
      ElMessage.success('Transaction record deleted successfully')
      await fetchTransactionRecords()
    } else {
      ElMessage.error('Failed to delete transaction record')
    }
  } catch (error) {
    if (error !== 'cancel') {
      console.error('Error deleting transaction record:', error)
      ElMessage.error('Failed to delete transaction record')
    }
  }
}

// 清空所有记录
const clearAllRecords = async () => {
  try {
    await ElMessageBox.confirm(
      'Are you sure you want to clear all transaction records? This action cannot be undone.',
      'Clear All Records',
      {
        confirmButtonText: 'Clear All',
        cancelButtonText: 'Cancel',
        type: 'warning',
      }
    )

    const userId = user.value?.id || user.value?.user_id
    const response = await del(`/slens/transaction_journal/clear/${userId}`)
    if (response && response.code === 200) {
      ElMessage.success('All transaction records cleared successfully')
      await fetchTransactionRecords()
    } else {
      ElMessage.error('Failed to clear transaction records')
    }
  } catch (error) {
    if (error !== 'cancel') {
      console.error('Error clearing transaction records:', error)
      ElMessage.error('Failed to clear transaction records')
    }
  }
}

// 格式化时间
const formatTime = (timestamp: string) => {
  const date = new Date(timestamp)
  return date.toLocaleString('en-US', {
    year: 'numeric',
    month: 'numeric',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false
  }).replace(/\//g, '/')
}

// 获取操作描述
const getActionDescription = (record: TransactionRecord) => {
  const actionInfo = actionTypeMap[record.action] || { icon: '❓', color: '#6b7280', label: record.action }
  const entityInfo = entityTypeMap[record.entity_type] || { icon: '📄', color: '#6b7280', label: record.entity_type }

  if (record.action === 'login') {
    return `Logged In to ${record.entity_name || 'SLens'}`
  } else if (record.action === 'logout') {
    return `Logged Out from ${record.entity_name || 'SLens'}`
  } else if (record.action === 'create') {
    return `Created ${entityInfo.label}: ${record.entity_name || 'Unknown'}`
  } else if (record.action === 'update') {
    return `Updated ${entityInfo.label}: ${record.entity_name || 'Unknown'}`
  } else if (record.action === 'delete') {
    return `Deleted ${entityInfo.label}: ${record.entity_name || 'Unknown'}`
  } else if (record.action === 'export') {
    return `Exported ${entityInfo.label}: ${record.entity_name || 'Unknown'}`
  } else if (record.action === 'import') {
    return `Imported ${entityInfo.label}: ${record.entity_name || 'Unknown'}`
  } else {
    return `${actionInfo.label} ${entityInfo.label}: ${record.entity_name || 'Unknown'}`
  }
}

// 自动刷新功能
const startAutoRefresh = () => {
  if (autoRefreshInterval.value) {
    clearInterval(autoRefreshInterval.value)
  }
  
  if (autoRefreshEnabled.value) {
    autoRefreshInterval.value = setInterval(() => {
      if (!loading.value) {
        fetchTransactionRecords()
      }
    }, 30000) // 每30秒自动刷新一次
  }
}

const stopAutoRefresh = () => {
  if (autoRefreshInterval.value) {
    clearInterval(autoRefreshInterval.value)
    autoRefreshInterval.value = null
  }
}

const toggleAutoRefresh = () => {
  autoRefreshEnabled.value = !autoRefreshEnabled.value
  if (autoRefreshEnabled.value) {
    startAutoRefresh()
  } else {
    stopAutoRefresh()
  }
}

// 处理全局数据变更事件
const handleDataChanged = async (event: Event) => {
  const customEvent = event as CustomEvent
  const { entity, action } = customEvent.detail
  
  console.log('[Notice Box] Data changed event:', customEvent.detail)
  
  // 当有相关操作时，刷新交易记录
  if (entity === 'project' || entity === 'template' || entity === 'shooting_plan' || entity === 'shot') {
    await fetchTransactionRecords()
  }
}

// 生命周期
onMounted(() => {
  fetchTransactionRecords()
  
  // 启动自动刷新
  startAutoRefresh()
  
  // 监听全局数据变更事件
  if (typeof window !== 'undefined') {
    window.addEventListener('slens:data:changed', handleDataChanged)
  }
})

onUnmounted(() => {
  // 停止自动刷新
  stopAutoRefresh()
  
  // 清理事件监听器
  if (typeof window !== 'undefined') {
    window.removeEventListener('slens:data:changed', handleDataChanged)
  }
})
</script>

<template>
  <div class="notice_main_content">
    <div class="notice_head" aria-label="Process navigation">
      <div class="card_head_left">
        <b class="content_title" style="font-size: 23px">Notice Box</b>

        <el-popover
          class="box-item"
          title="About Notice Box"
          content=""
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

      <div class="header-actions">
        <el-button 
          :type="autoRefreshEnabled ? 'success' : 'info'" 
          @click="toggleAutoRefresh"
          :title="autoRefreshEnabled ? 'Auto refresh enabled (30s)' : 'Auto refresh disabled'"
        >
          <el-icon><Refresh /></el-icon>
          {{ autoRefreshEnabled ? 'Auto On' : 'Auto Off' }}
        </el-button>
        <el-button type="primary" @click="fetchTransactionRecords" :loading="loading">
          <el-icon><Refresh /></el-icon>
          Refresh
        </el-button>
        <el-button type="danger" @click="clearAllRecords" :disabled="transactionRecords.length === 0">
          <el-icon><Delete /></el-icon>
          Clear All
        </el-button>
      </div>
    </div>

    <div class="notice_design">
       <!-- 简化的记录列表 -->
       <div class="simple-records-list">
         <el-empty v-if="!loading && transactionRecords.length === 0" description="No transaction records found" />

         <div v-else class="records-container">
           <div
             v-for="record in sortedRecords"
             :key="record.id"
             class="simple-record-item"
           >
             <div class="record-left">
               <div class="action-icon">
                 <el-icon :size="20" :color="actionTypeMap[record.action]?.color || '#6b7280'">
                   <component :is="actionTypeMap[record.action]?.icon || Warning" />
                 </el-icon>
               </div>
               <div class="record-info">
                 <div class="record-title">{{ getActionDescription(record) }}</div>
                 <div class="record-meta">
                   <span>{{ entityTypeMap[record.entity_type]?.label || record.entity_type }}</span>
                   <span v-if="record.details">• {{ record.details }}</span>
                   <span v-if="record.ip_address">• {{ record.ip_address }}</span>
                 </div>
               </div>
             </div>

             <div class="record-right">
               <span class="record-time">{{ formatTime(record.timestamp) }}</span>
               <el-button
                 type="danger"
                 size="small"
                 text
                 @click="deleteRecord(record)"
                 class="delete-btn"
               >
                 <el-icon><Delete /></el-icon>
               </el-button>
             </div>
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

.notice_main_content {
  min-height: 100%;
  background: #f5f6f8;
  border-radius: 15px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
  overflow: hidden;               /* clip inner corners to match parent radius */
  display: flex;                  /* create column layout for header/body/footer */
  flex-direction: column;
}
.notice_head {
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
.notice_design {
  flex: 1;
  padding: 2vh;
  margin: 0;
  overflow-y: auto;
}

/* 简化的记录列表样式 */
.simple-records-list {
  height: 100%;
  overflow-y: auto;
}

.records-container {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.simple-record-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 1rem;
  background: white;
  border-radius: 8px;
  border: 1px solid #e5e7eb;
  transition: all 0.2s ease;
}

.simple-record-item:hover {
  border-color: #d1d5db;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.05);
}

.record-left {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  flex: 1;
  min-width: 0;
}

.action-icon {
  width: 2rem;
  height: 2rem;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #f3f4f6;
  border-radius: 6px;
}

.record-info {
  flex: 1;
  min-width: 0;
}

.record-title {
  font-size: 1rem;
  font-weight: 600;
  color: #1f2937;
  margin-bottom: 0.25rem;
  line-height: 1.4;
}

.record-meta {
  font-size: 0.875rem;
  color: #6b7280;
  line-height: 1.4;
}

.record-meta span {
  margin-right: 0.5rem;
}

.record-right {
  display: flex;
  align-items: center;
  gap: 1rem;
  flex-shrink: 0;
}

.record-time {
  font-size: 0.875rem;
  color: #9ca3af;
  white-space: nowrap;
}

.delete-btn {
  padding: 0.25rem;
  min-height: auto;
}

/* 移动端响应式 */
@media (max-width: 768px) {
  .simple-record-item {
    flex-direction: column;
    align-items: stretch;
    gap: 0.75rem;
  }

  .record-right {
    justify-content: space-between;
  }
}

.project_img img {
  width: 3vh;
  height: 3vh;
  border-radius: 0.5vh;
  box-shadow: 0.2vh 0.2vh 0.4vh rgba(0,0,0,0.2);
}

@keyframes spin {
  0% { transform: rotate(0deg); }
  100% { transform: rotate(360deg); }
}

.loading-spinner p {
  color: #666;
  font-size: 14px;
  margin: 0;
}

@media (max-width: 640px) {
  .notice_main_content {
    min-height: 100%;
    background: #f5f6f8;
    border-radius: 15px;
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
    overflow: hidden; /* clip inner corners to match parent radius */
    display: flex; /* create column layout for header/body/footer */
    flex-direction: column;
  }

  .notice_head {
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
}
</style>
