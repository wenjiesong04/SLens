<script setup lang="ts">
import { ref, onMounted, computed, watch, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { ArrowLeft } from '@element-plus/icons-vue'
import { getPlanLenses as fetchPlanLenses, getProjectPlans, type LensDTO, type ShootingPlanDTO } from '@/api/plans'
import { useProjectsStore } from '@/stores/projects'
import { useUserStore } from '@/stores/user'
import { useTemplatesStore } from '@/stores/templates'
import html2canvas from 'html2canvas'
import jsPDF from 'jspdf'
import * as XLSX from 'xlsx'
import { logExport } from '@/utils/transactionLogger'
import { formatDate } from '@/utils/time'

// 路由信息
const route = useRoute()
const router = useRouter()

// 使用stores
const projectsStore = useProjectsStore()
const userStore = useUserStore()
const templatesStore = useTemplatesStore()

// 导出类型
type ExportType = 'storyboard_preview' | 'storyboard_production' | 'shooting_plan'

// 页面状态
const loading = ref(false)
const exportType = ref<ExportType>('storyboard_production')

// 页面设置
const pageSettings = ref({
  orientation: 'landscape',
  textSize: 'medium',
  imageSize: 'medium',
  navigationColor: '#f59fc2',
  logo: 'SLens'
})

// 数据
const projectData = ref<any>(null)
const planData = ref<any>(null)
const lensData = ref<LensDTO[]>([])
const plansData = ref<ShootingPlanDTO[]>([])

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

const hasData = computed(() => {
  switch (exportType.value) {
    case 'storyboard_preview':
    case 'storyboard_production':
      return lensData.value.length > 0
    case 'shooting_plan':
      return plansData.value.length > 0
    default:
      return false
  }
})

// 默认列配置（兜底）
const DEFAULT_COLUMNS = [
  { key: 'storyboard', label: 'Storyboard' },
  { key: 'reference', label: 'Reference' },
  { key: 'scenery', label: 'Scene' },
  { key: 'duration_seconds', label: 'Duration(s)' },
  { key: 'content', label: 'Content' },
  { key: 'remark', label: 'Remark' },
  { key: 'scenario_expectations', label: 'Scenario' },
  { key: 'camera_angle', label: 'Camera Angle' },
  { key: 'sound', label: 'Sound' },
  { key: 'movement_mirror', label: 'Movement' },
  { key: 'camera_support', label: 'Support' },
  { key: 'focal_length', label: 'Focal Length(mm)' }
]

// 计算属性：当前模板的列配置
const currentTemplateColumns = computed(() => {
  console.log('Project data:', projectData.value)
  console.log('Template ID:', projectData.value?.template)
  console.log('Available templates:', templatesStore.templates)

  if (!projectData.value?.template) {
    console.log('No template ID found, using default columns')
    return DEFAULT_COLUMNS
  }

  const templateInfo = templatesStore.templates.find(t => t.id === projectData.value.template)
  console.log('Found template info:', templateInfo)

  if (!templateInfo?.columnConfig) {
    console.log('No column config found, using default columns')
    return DEFAULT_COLUMNS
  }

  console.log('Column config:', templateInfo.columnConfig)
  return templateInfo.columnConfig
})

// 有效列配置（模板列或默认列）
const effectiveColumns = computed(() => {
  return currentTemplateColumns.value.length > 0
    ? currentTemplateColumns.value
    : DEFAULT_COLUMNS
})

// 网格样式计算
const gridStyle = computed(() => {
  // 总列数 = 1个Shot No + effectiveColumns.length个数据列
  const totalColumns = 1 + effectiveColumns.value.length
  console.log('Grid style calculation:', {
    effectiveColumnsLength: effectiveColumns.value.length,
    totalColumns,
    effectiveColumns: effectiveColumns.value,
    gridTemplateColumns: `80px repeat(${effectiveColumns.value.length}, minmax(0, 1fr))`
  })
  // 80px 给镜号；其余列统一分配纸内宽度
  return { gridTemplateColumns: `80px repeat(${effectiveColumns.value.length}, minmax(0, 1fr))` }
})

// 动态样式计算 - 根据设置调整字体和图片大小
const dynamicStyles = computed(() => {
  const textSizeMap = {
    small: '10px',
    medium: '12px',
    large: '14px'
  }

  const imageSizeMap = {
    small: '40px',
    medium: '50px',
    large: '60px'
  }

  const cardTextSizeMap = {
    small: '0.8rem',
    medium: '0.9rem',
    large: '1rem'
  }

  const cardImageHeightMap = {
    small: '150px',
    medium: '200px',
    large: '250px'
  }

  return {
    '--text-size': textSizeMap[pageSettings.value.textSize as keyof typeof textSizeMap] || '12px',
    '--image-height': imageSizeMap[pageSettings.value.imageSize as keyof typeof imageSizeMap] || '50px',
    '--card-text-size': cardTextSizeMap[pageSettings.value.textSize as keyof typeof cardTextSizeMap] || '0.9rem',
    '--card-image-height': cardImageHeightMap[pageSettings.value.imageSize as keyof typeof cardImageHeightMap] || '200px'
  }
})

// 字段映射函数
const getFieldValue = (lens: any, fieldKey: string) => {
  // 字段映射表
  const fieldMap: { [key: string]: string } = {
    'scenery': 'scenery',
    'duration': 'duration_seconds',
    'content': 'content',
    'remark': 'remark',
    'scenario': 'scenario_expectations',
    'sound': 'sound',
    'cameraAngle': 'camera_angle',
    'movement': 'movement_mirror',
    'support': 'camera_support',
    'focalLength': 'focal_length'
  }

  const actualField = fieldMap[fieldKey] || fieldKey
  const value = lens[actualField]

  // 特殊处理
  if (fieldKey === 'focalLength' && value) {
    return `${value}mm`
  }
  if (fieldKey === 'duration' && value) {
    return `${value}秒`
  }

  return value || '无'
}

// 纸张缩放逻辑
const fitPaperScale = () => {
  const previewEl = document.querySelector('.paper-preview') as HTMLElement
  const paperEl = document.querySelector('.paper') as HTMLElement
  const zoomEl = document.querySelector('.paper-zoom') as HTMLElement

  if (!previewEl || !paperEl || !zoomEl) return

  const vw = previewEl.clientWidth - 32 // 减去padding
  const vh = previewEl.clientHeight - 32

  // A4基准尺寸
  const BASE_W = pageSettings.value.orientation === 'portrait' ? 794 : 1123
  const BASE_H = pageSettings.value.orientation === 'portrait' ? 1123 : 794

  // 计算缩放比例，允许放大到1.2倍以便查看
  const scale = Math.min(vw / BASE_W, vh / BASE_H, 1.2)

  console.log('Paper scaling:', {
    orientation: pageSettings.value.orientation,
    vw, vh,
    BASE_W, BASE_H,
    scale,
    paperClasses: paperEl.className
  })

  zoomEl.style.setProperty('--paper-scale', String(scale))
  zoomEl.style.transform = `scale(${scale})`
}

// 监听窗口大小变化
const handleResize = () => {
  fitPaperScale()
}

// 获取总项目数
const getTotalItems = () => {
  switch (exportType.value) {
    case 'storyboard_preview':
    case 'storyboard_production':
      return lensData.value.length
    case 'shooting_plan':
      return plansData.value.length
    default:
      return 0
  }
}

// 获取总时长
const getTotalDuration = () => {
  switch (exportType.value) {
    case 'storyboard_preview':
    case 'storyboard_production':
      return lensData.value.reduce((total, lens) => total + (lens.duration_seconds || 0), 0)
    case 'shooting_plan':
      return plansData.value.reduce((total, plan) => total + (plan.lenses_count || 0), 0)
    default:
      return 0
  }
}

// 获取总镜头数（用于Shooting Plan导出）
const getTotalShots = () => {
  if (exportType.value === 'shooting_plan') {
    return plansData.value.reduce((total, plan) => total + (plan.lenses_count || 0), 0)
  }
  return lensData.value.length
}

// 初始化页面
const initializePage = async () => {
  const type = route.query.type as ExportType
  const projectId = route.query.projectId as string
  const planId = route.query.planId as string

  if (!type) {
    ElMessage.error('Invalid export type')
    router.push('/project')
    return
  }

  exportType.value = type

  // 获取项目信息
  if (projectId) {
    const userId = userStore.getCurrentUserId()
    if (userId) {
      await projectsStore.fetchByUser(userId)
      projectData.value = projectsStore.projects.find(p => p.id === parseInt(projectId))

      // 初始化模板数据
      if (templatesStore.initializeUserTemplates) {
        await templatesStore.initializeUserTemplates(userId.toString())
      }
    }
  }

  // 根据类型加载数据
  await loadDataByType(type, projectId, planId)
}

// 根据类型加载数据
const loadDataByType = async (type: ExportType, projectId?: string, planId?: string) => {
  loading.value = true

  try {
    switch (type) {
      case 'storyboard_preview':
      case 'storyboard_production':
        if (planId) {
          const response = await fetchPlanLenses(parseInt(planId))
          if (response.code === 200 && response.data) {
            lensData.value = response.data
          }
        }
        break

      case 'shooting_plan':
        if (projectId) {
          const response = await getProjectPlans(parseInt(projectId))
          if (response.code === 200 && response.data) {
            plansData.value = response.data
            // 加载所有plan的shot数据
            const allLenses: LensDTO[] = []
            for (const plan of response.data) {
              const lensesResponse = await fetchPlanLenses(plan.id)
              if (lensesResponse.code === 200 && lensesResponse.data) {
                allLenses.push(...lensesResponse.data)
              }
            }
            lensData.value = allLenses
          }
        }
        break
    }
  } catch (error) {
    console.error('Failed to load data:', error)
    ElMessage.error('Failed to load data for export')
  } finally {
    loading.value = false
  }
}

// 生成预览 - 已删除，因为页面本身就是预览

// 执行导出
const executeExport = async (format: string, settings: any) => {
  if (!hasData.value) {
    ElMessage.warning('No data available for export')
    return
  }

  // 侧边栏临时传入的设置（如方向等）即时生效
  if (settings && typeof settings === 'object') {
    handleSettingsChanged(settings)
  }

  try {
    if (format === 'pdf') {
      await exportToPDF()
    } else if (format === 'excel') {
      // Storyboard Preview 不支持 Excel 导出
      if (exportType.value === 'storyboard_preview') {
        ElMessage.warning('Excel export is not available for Storyboard Preview')
        return
      }
      await exportToExcel()
    } else if (format === 'image') {
      await exportToImage()
    } else {
      ElMessage.error('Unknown export format')
    }
  } catch (error) {
    console.error('Export failed:', error)
    ElMessage.error('Export failed')
  }
}

// PDF导出
const exportToPDF = async () => {
  const paper = document.querySelector('.paper') as HTMLElement
  if (!paper) {
    ElMessage.error('No paper content found')
    return
  }

  // ① 暂时关闭预览缩放，避免 html2canvas 在 transform 场景下的重影
  const zoomEl = document.querySelector('.paper-zoom') as HTMLElement | null
  const prevTransform = zoomEl ? zoomEl.style.transform : ''
  const prevTransition = zoomEl ? zoomEl.style.transition : ''
  if (zoomEl) {
    zoomEl.style.transform = 'none'
    zoomEl.style.transition = 'none'
  }

  ElMessage.info('PDF export initiated...')
  await Promise.resolve()

  // ② 精简参数，避免与 transform/滚动交互产生绘制两次
  const canvas = await html2canvas(paper, {
    scale: 2,
    useCORS: true,
    backgroundColor: '#fff',
    scrollX: 0,
    scrollY: 0,
    removeContainer: true
  })

  // ③ 恢复预览缩放
  if (zoomEl) {
    zoomEl.style.transform = prevTransform
    zoomEl.style.transition = prevTransition
  }

  const orientation = pageSettings.value.orientation === 'portrait' ? 'p' : 'l'
  const pdf = new jsPDF({
    orientation,
    unit: 'px',
    format: [canvas.width, canvas.height]
  })

  const pageW = pdf.internal.pageSize.getWidth()
  const imgW = pageW
  const imgH = (canvas.height * imgW) / canvas.width
  const pageH = pdf.internal.pageSize.getHeight()

  const imgData = canvas.toDataURL('image/png', 1.0)

  // 首页
  pdf.addImage(imgData, 'PNG', 0, 0, imgW, imgH)

  // 超过一页则自动分页
  let heightLeft = imgH - pageH
  let position = -pageH
  while (heightLeft > 0) {
    pdf.addPage([canvas.width, canvas.height], orientation)
    pdf.addImage(imgData, 'PNG', 0, position, imgW, imgH)
    heightLeft -= pageH
    position -= pageH
  }

  const fileName = `${pageTitle.value.replace(/\s+/g, '_')}.pdf`
  pdf.save(fileName)
  
  // 记录导出操作
  await logExport('PDF', fileName)
  
  ElMessage.success('PDF export completed')
}

// Excel导出（使用真正的xlsx格式）
const exportToExcel = async () => {
  ElMessage.info('Excel export initiated...')

  try {
    // 使用模板列生成表头
    const headers = ['Shot No', ...effectiveColumns.value.map(c => c.label)]

    // 生成数据行
    const data = lensData.value.map(lens => {
      const row: any[] = [lens.lens_no]

      for (const col of effectiveColumns.value) {
        if (col.key === 'storyboard') {
          // 图片URL截断处理，避免Excel单元格字符限制
          const imageUrl = lens.storyboard_image || ''
          row.push(imageUrl.length > 100 ? imageUrl.substring(0, 100) + '...' : imageUrl)
        } else if (col.key === 'reference') {
          // 图片URL截断处理
          const imageUrl = lens.reference_image || ''
          row.push(imageUrl.length > 100 ? imageUrl.substring(0, 100) + '...' : imageUrl)
        } else {
          // 其他字段也做长度限制，防止超长文本
          const value = getFieldValue(lens, col.key)
          const strValue = String(value || '')
          row.push(strValue.length > 1000 ? strValue.substring(0, 1000) + '...' : strValue)
        }
      }

      return row
    })

    // 创建工作表
    const ws = XLSX.utils.aoa_to_sheet([headers, ...data])

    // 设置列宽
    const colWidths = effectiveColumns.value.map(col => {
      if (col.key === 'storyboard' || col.key === 'reference') return { wch: 25 }
      if (col.key === 'content' || col.key === 'remark' || col.key === 'scenario_expectations') return { wch: 30 }
      return { wch: 15 }
    })
    ws['!cols'] = [{ wch: 10 }, ...colWidths] // Shot No + 模板列

    // 创建工作簿
    const wb = XLSX.utils.book_new()
    XLSX.utils.book_append_sheet(wb, ws, 'Shots')

    // 导出文件
    const fileName = `${pageTitle.value.replace(/\s+/g, '_')}.xlsx`
    XLSX.writeFile(wb, fileName)

    // 记录导出操作
    await logExport('Excel', fileName)

    ElMessage.success('Excel export completed')
  } catch (error) {
    console.error('Excel export failed:', error)
    ElMessage.error('Excel export failed')
  }
}

// 图片导出
const exportToImage = async () => {
  const paper = document.querySelector('.paper') as HTMLElement
  if (!paper) {
    ElMessage.error('No paper content found')
    return
  }

  // ① 暂时关闭预览缩放，避免 html2canvas 在 transform 场景下的重影
  const zoomEl = document.querySelector('.paper-zoom') as HTMLElement | null
  const prevTransform = zoomEl ? zoomEl.style.transform : ''
  const prevTransition = zoomEl ? zoomEl.style.transition : ''
  if (zoomEl) {
    zoomEl.style.transform = 'none'
    zoomEl.style.transition = 'none'
  }

  ElMessage.info('Image export initiated...')
  await Promise.resolve()

  // ② 精简参数，避免与 transform/滚动交互产生绘制两次
  const canvas = await html2canvas(paper, {
    scale: 2,
    useCORS: true,
    backgroundColor: '#fff',
    scrollX: 0,
    scrollY: 0,
    removeContainer: true
  })

  // ③ 恢复预览缩放
  if (zoomEl) {
    zoomEl.style.transform = prevTransform
    zoomEl.style.transition = prevTransition
  }

  const imgData = canvas.toDataURL('image/png', 1.0)
  const fileName = `${pageTitle.value.replace(/\s+/g, '_')}.png`
  const link = document.createElement('a')
  link.href = imgData
  link.download = fileName
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)

  // 记录导出操作
  await logExport('Image', fileName)

  ElMessage.success('Image export completed')
}

// 生成PDF内容
const generatePDFContent = () => {
  const title = projectData.value?.title || 'Untitled Project'
  const planName = route.query.planName as string || ''

  let content = ''

  switch (exportType.value) {
    case 'storyboard_preview':
      content = generateStoryboardPreviewContent()
      break
    case 'storyboard_production':
      content = generateStoryboardProductionContent()
      break
    case 'shooting_plan':
      content = generateShootingPlanContent()
      break
  }

  return `
    <html lang="en">
      <head>
        <meta charset="utf-8">
        <title>${title} - ${pageTitle.value}</title>
        <style>
          body {
            font-family: 'Arial', sans-serif;
            margin: 20px;
            line-height: 1.6;
            color: #333;
          }
          h2 {
            color: #f59fc2;
            border-bottom: 2px solid #f59fc2;
            padding-bottom: 10px;
            margin-bottom: 20px;
          }
          .project-info {
            background: #f8f9fa;
            padding: 15px;
            border-radius: 8px;
            margin-bottom: 20px;
          }
          .shot-item {
            margin-bottom: 20px;
            padding: 15px;
            border: 1px solid #e9ecef;
            border-radius: 8px;
          }
          .shot-header {
            font-weight: bold;
            color: #f59fc2;
            margin-bottom: 10px;
          }
          .shot-details {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 10px;
            margin-bottom: 10px;
          }
          .detail-item {
            display: flex;
            justify-content: space-between;
          }
          .detail-label {
            font-weight: 500;
            color: #666;
          }
          .detail-value {
            color: #333;
          }
          .footer {
            margin-top: 40px;
            text-align: center;
            color: #666;
            font-size: 12px;
          }
          /* Storyboard Preview Grid Styles */
          .storyboard-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
            gap: 20px;
            margin-top: 20px;
          }
          .shot-card {
            background: white;
            border-radius: 12px;
            box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
            border: 1px solid #e5e7eb;
            overflow: hidden;
            page-break-inside: avoid;
          }
          .card-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 15px;
            background: #f8f9fa;
            border-bottom: 1px solid #e9ecef;
          }
          .shot-title {
            font-size: ${pageSettings.value.textSize === 'small' ? '1rem' : pageSettings.value.textSize === 'large' ? '1.3rem' : '1.1rem'};
            font-weight: bold;
            color: #333;
          }
          .initial-badge {
            background: #fbbf24;
            color: #92400e;
            padding: 0.2rem 0.6rem;
            border-radius: 12px;
            font-size: 0.8rem;
            font-weight: 600;
          }
          .card-image {
            width: 100%;
            height: ${pageSettings.value.imageSize === 'small' ? '150px' : pageSettings.value.imageSize === 'large' ? '250px' : '200px'};
            background: #f8f9fa;
            display: flex;
            align-items: center;
            justify-content: center;
            overflow: hidden;
          }
          .card-image img {
            width: 100%;
            height: 100%;
            object-fit: cover;
          }
          .image-placeholder {
            color: #999;
            font-style: italic;
          }
          .card-tags {
            padding: 15px;
            display: flex;
            gap: 8px;
            flex-wrap: wrap;
          }
          .tag {
            padding: 0.3rem 0.8rem;
            border-radius: 12px;
            font-size: 0.8rem;
            font-weight: 500;
            color: white;
          }
          .shot-type-tag { background: #f59fc2; }
          .scenario-tag { background: #a78bfa; }
          .movement-tag { background: #60a5fa; }
          .card-details {
            padding: 15px;
            display: flex;
            flex-direction: column;
            gap: 8px;
          }
          .detail-row {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 0.3rem 0;
          }
          .detail-label {
            font-size: ${pageSettings.value.textSize === 'small' ? '0.8rem' : pageSettings.value.textSize === 'large' ? '1rem' : '0.9rem'};
            color: #6c757d;
            font-weight: 500;
          }
          .detail-value {
            font-size: ${pageSettings.value.textSize === 'small' ? '0.8rem' : pageSettings.value.textSize === 'large' ? '1rem' : '0.9rem'};
            color: #333;
          }
          .card-content {
            padding: 15px;
            display: flex;
            flex-direction: column;
            gap: 1rem;
          }
          .content-section {
            display: flex;
            flex-direction: column;
            gap: 0.5rem;
          }
          .content-label {
            font-size: ${pageSettings.value.textSize === 'small' ? '0.8rem' : pageSettings.value.textSize === 'large' ? '1rem' : '0.9rem'};
            color: #6c757d;
            font-weight: 500;
          }
          .content-box {
            border: 1px solid #e9ecef;
            border-radius: 6px;
            padding: 0.8rem;
            background: #f8f9fa;
            min-height: 3rem;
            display: flex;
            align-items: center;
          }
          .content-text {
            font-size: ${pageSettings.value.textSize === 'small' ? '0.8rem' : pageSettings.value.textSize === 'large' ? '1rem' : '0.9rem'};
            color: #333;
            line-height: 1.4;
          }
          .remark-text {
            font-size: ${pageSettings.value.textSize === 'small' ? '0.75rem' : pageSettings.value.textSize === 'large' ? '0.95rem' : '0.85rem'};
            color: #6c757d;
            line-height: 1.3;
          }
        </style>
      </head>
      <body>
        <h2>${title}${planName ? ` - ${planName}` : ''}</h2>
        <div class="project-info">
          <strong>Export Type:</strong> ${pageTitle.value}<br>
          <strong>Export Date:</strong> ${formatDate(new Date())}<br>
          <strong>${exportType.value === 'shooting_plan' ? 'Total Plans:' : 'Total Shots:'}</strong> ${getTotalItems()}<br>
          ${exportType.value === 'shooting_plan' ? `<strong>Total Shots:</strong> ${getTotalShots()}<br>` : ''}
          ${exportType.value !== 'shooting_plan' ? `<strong>Total Duration:</strong> ${getTotalDuration()}s<br>` : ''}
        </div>
        ${content}
        <div class="footer">Exported from SLens - ${formatDate(new Date())}</div>
      </body>
    </html>
  `
}

// 生成故事板预览内容
const generateStoryboardPreviewContent = () => {
  return `
    <div class="storyboard-grid">
      ${lensData.value.map((lens, index) => `
        <div class="shot-card">
          <div class="card-header">
            <span class="shot-title">Shot ${lens.lens_no}</span>
            ${isInitialLens(lens) ? '<span class="initial-badge">Initial</span>' : ''}
          </div>

          <div class="card-image">
            ${lens.storyboard_image ?
              `<img src="${lens.storyboard_image}" alt="Shot ${lens.lens_no}" />` :
              '<div class="image-placeholder">No Image</div>'
            }
          </div>

          <div class="card-tags">
            ${lens.scenery ? `<span class="tag shot-type-tag">${lens.scenery}</span>` : ''}
            ${lens.scenario_expectations ? `<span class="tag scenario-tag">${lens.scenario_expectations}</span>` : ''}
            ${lens.movement_mirror ? `<span class="tag movement-tag">${lens.movement_mirror}</span>` : ''}
          </div>

          <div class="card-details">
            <div class="detail-row">
              <span class="detail-label">Focal Length:</span>
              <span class="detail-value">${lens.focal_length ? lens.focal_length + 'mm' : 'Null'}</span>
            </div>
            <div class="detail-row">
              <span class="detail-label">Camera Angle:</span>
              <span class="detail-value">${lens.camera_angle || 'Null'}</span>
            </div>
            <div class="detail-row">
              <span class="detail-label">Duration:</span>
              <span class="detail-value">${lens.duration_seconds || 0}s</span>
            </div>
            <div class="detail-row">
              <span class="detail-label">Sound:</span>
              <span class="detail-value">${lens.sound || 'Null'}</span>
            </div>
            <div class="detail-row">
              <span class="detail-label">Camera Support:</span>
              <span class="detail-value">${lens.camera_support || 'Null'}</span>
            </div>
          </div>

          <div class="card-content">
            <div class="content-section">
              <span class="content-label">Content:</span>
              <div class="content-box">
                <div class="content-text">${lens.content || 'Null'}</div>
              </div>
            </div>
            <div class="content-section">
              <span class="content-label">Remark:</span>
              <div class="content-box">
                <div class="remark-text">${lens.remark && lens.remark !== 'none' ? lens.remark : 'Null'}</div>
              </div>
            </div>
          </div>
        </div>
      `).join('')}
    </div>
  `
}

// 生成故事板制作内容
const generateStoryboardProductionContent = () => {
  return lensData.value.map((lens, index) => `
    <div class="shot-item">
      <div class="shot-header">Shot ${lens.lens_no}</div>
      <div class="shot-details">
        <div class="detail-item">
          <span class="detail-label">Scene:</span>
          <span class="detail-value">${lens.scenery || 'N/A'}</span>
        </div>
        <div class="detail-item">
          <span class="detail-label">Duration:</span>
          <span class="detail-value">${lens.duration_seconds || 0}s</span>
        </div>
        <div class="detail-item">
          <span class="detail-label">Camera Angle:</span>
          <span class="detail-value">${lens.camera_angle || 'N/A'}</span>
        </div>
        <div class="detail-item">
          <span class="detail-label">Movement:</span>
          <span class="detail-value">${lens.movement_mirror || 'N/A'}</span>
        </div>
        <div class="detail-item">
          <span class="detail-label">Support:</span>
          <span class="detail-value">${lens.camera_support || 'N/A'}</span>
        </div>
        <div class="detail-item">
          <span class="detail-label">Focal Length:</span>
          <span class="detail-value">${lens.focal_length || 'N/A'}mm</span>
        </div>
        <div class="detail-item">
          <span class="detail-label">Sound:</span>
          <span class="detail-value">${lens.sound || 'N/A'}</span>
        </div>
        <div class="detail-item">
          <span class="detail-label">Scenario:</span>
          <span class="detail-value">${lens.scenario_expectations || 'N/A'}</span>
        </div>
      </div>
      <div class="shot-content">
        <strong>Content:</strong> ${lens.content || 'No content'}
      </div>
      ${lens.remark && lens.remark !== 'none' ? `<div><strong>Remark:</strong> ${lens.remark}</div>` : ''}
    </div>
  `).join('')
}

// 生成拍摄计划内容
const generateShootingPlanContent = () => {
  return plansData.value.map((plan, index) => `
    <div class="shot-item">
      <div class="shot-header">Plan ${index + 1}: ${plan.scenes_title}</div>
      <div class="shot-details">
        <div class="detail-item">
          <span class="detail-label">Shooting Date:</span>
          <span class="detail-value">${plan.shooting_date || 'N/A'}</span>
        </div>
        <div class="detail-item">
          <span class="detail-label">Shooting Time:</span>
          <span class="detail-value">${plan.shooting_time || 'N/A'}</span>
        </div>
        <div class="detail-item">
          <span class="detail-label">Time Period:</span>
          <span class="detail-value">${plan.time_period || 'N/A'}</span>
        </div>
        <div class="detail-item">
          <span class="detail-label">Location:</span>
          <span class="detail-value">${plan.shooting_location || 'N/A'}</span>
        </div>
        <div class="detail-item">
          <span class="detail-label">Interior/Exterior:</span>
          <span class="detail-value">${plan.interior_or_exterior || 'N/A'}</span>
        </div>
        <div class="detail-item">
          <span class="detail-label">Lenses Count:</span>
          <span class="detail-value">${plan.lenses_count || 0}</span>
        </div>
      </div>
    </div>
  `).join('')
}

// 生成CSV内容
const generateCSVContent = () => {
  let csvContent = ''

  switch (exportType.value) {
    case 'storyboard_preview':
    case 'storyboard_production':
      csvContent = generateLensCSV()
      break
    case 'shooting_plan':
      csvContent = generatePlansCSV()
      break
  }

  return csvContent
}

// 生成镜头CSV（使用模板列）
const generateLensCSV = () => {
  // 1) 头部：Shot No + 模板列标题
  const headers = ['Shot No', ...effectiveColumns.value.map(c => c.label)]

  // 2) 每一行：按模板列的 key 取值
  const rows = lensData.value.map(lens => {
    const values = effectiveColumns.value.map(col => {
      // 图片列：CSV里只能放链接或占位，并截断长URL
      if (col.key === 'storyboard') {
        const imageUrl = lens.storyboard_image || ''
        return imageUrl.length > 100 ? imageUrl.substring(0, 100) + '...' : imageUrl
      }
      if (col.key === 'reference') {
        const imageUrl = lens.reference_image || ''
        return imageUrl.length > 100 ? imageUrl.substring(0, 100) + '...' : imageUrl
      }

      // 其它列：复用你已经写好的字段映射
      const v = getFieldValue(lens, col.key)
      const strValue = String(v ?? '')
      // 避免逗号/换行破坏 CSV，并限制长度
      const truncatedValue = strValue.length > 1000 ? strValue.substring(0, 1000) + '...' : strValue
      return truncatedValue.replace(/"/g, '""')
    })
    return [lens.lens_no, ...values]
  })

  // 3) 拼接 CSV
  const all = [headers, ...rows]
  return all.map(row => row.map(cell => `"${cell}"`).join(',')).join('\n')
}

// 生成计划CSV
const generatePlansCSV = () => {
  const headers = [
    'Plan Name', 'Shooting Date', 'Shooting Time', 'Time Period',
    'Location', 'Interior/Exterior', 'Lenses Count'
  ]

  const rows = plansData.value.map(plan => [
    plan.scenes_title,
    plan.shooting_date || '',
    plan.shooting_time || '',
    plan.time_period || '',
    plan.shooting_location || '',
    plan.interior_or_exterior || '',
    plan.lenses_count || 0
  ])

  return [headers, ...rows].map(row => row.join(',')).join('\n')
}

// 获取导出类型标签
const getExportTypeLabel = () => {
  switch (exportType.value) {
    case 'storyboard_preview':
      return '故事板'
    case 'storyboard_production':
      return '分镜'
    case 'shooting_plan':
      return '拍摄计划'
    default:
      return '导出'
  }
}

// 获取指定plan的镜头数据
const getPlanLenses = async (planId: number): Promise<LensDTO[]> => {
  try {
    const response = await fetchPlanLenses(planId)
    if (response.code === 200 && response.data) {
      return response.data
    }
    return []
  } catch (error) {
    console.error('Failed to fetch plan lenses:', error)
    return []
  }
}

// 判断是否为初始镜头
const isInitialLens = (lens: LensDTO): boolean => {
  const hasContent = lens.content && lens.content.trim() !== ''
  const hasStoryboardImage = lens.storyboard_image && lens.storyboard_image.trim() !== ''
  const hasReferenceImage = lens.reference_image && lens.reference_image.trim() !== ''
  const hasScenery = lens.scenery && lens.scenery.trim() !== ''
  const hasDuration = lens.duration_seconds && lens.duration_seconds > 0
  const hasScenario = lens.scenario_expectations && lens.scenario_expectations.trim() !== ''
  const hasSound = lens.sound && lens.sound.trim() !== ''
  const hasCameraAngle = lens.camera_angle && lens.camera_angle.trim() !== ''
  const hasMovement = lens.movement_mirror && lens.movement_mirror.trim() !== ''
  const hasSupport = lens.camera_support && lens.camera_support.trim() !== ''
  const hasFocalLength = lens.focal_length && lens.focal_length > 0

  const filledFields = [hasContent, hasStoryboardImage, hasReferenceImage, hasScenery,
                       hasDuration, hasScenario, hasSound, hasCameraAngle, hasMovement,
                       hasSupport, hasFocalLength].filter(Boolean).length

  return filledFields <= 2
}

// 返回上一页
const goBack = () => {
  router.go(-1)
}

// 监听自定义事件
onMounted(() => {
  initializePage()
  exposeExportAPI()

  // 监听来自侧边栏的事件
  if (typeof window !== 'undefined') {
    window.addEventListener('export:execute', handleExecuteExport)
    window.addEventListener('export:settingsChanged', handleSettingsChangeEvt)
    window.addEventListener('resize', handleResize)
  }

  // 初始化缩放
  setTimeout(() => {
    fitPaperScale()
  }, 100)
})

onUnmounted(() => {
  if (typeof window !== 'undefined') {
    window.removeEventListener('export:execute', handleExecuteExport)
    window.removeEventListener('export:settingsChanged', handleSettingsChangeEvt)
    window.removeEventListener('resize', handleResize)
  }
})

// 处理设置变化
const handleSettingsChanged = (settings: any) => {
  console.log('Settings changed:', settings)
  pageSettings.value = { ...pageSettings.value, ...settings }
  console.log('Updated pageSettings:', pageSettings.value)
  // 设置变化后重新计算缩放
  setTimeout(() => {
    fitPaperScale()
  }, 100)
}

// expose for external triggers (sidebar can call: window.SLensExport.execute('pdf', {...}))
const exposeExportAPI = () => {
  if (typeof window !== 'undefined') {
    ;(window as any).SLensExport = {
      execute: (format: string, settings?: any) => executeExport(format, settings)
    }
  }
}

// stable event handlers to properly add/remove
const handleExecuteExport = (event: any) => executeExport(event?.detail?.format, event?.detail?.settings)
const handleSettingsChangeEvt = (event: any) => handleSettingsChanged(event?.detail)

// 监听路由变化
watch(() => route.query, () => {
  initializePage()
}, { immediate: true })
</script>

<template>
  <div class="export_main_content">
    <div class="export_head" aria-label="Process navigation">
      <div class="card_head_left">

        <el-button @click="goBack" :icon="ArrowLeft" circle />
        <h2>{{ pageTitle }}</h2>
        <el-popover
          class="box-item"
          title="About Export"
          content="Export your project data in various formats including PDF, Excel, and images."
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

      <div class="header-right">
        <span class="project-info" v-if="projectData">
          {{ projectData.title }}
        </span>
      </div>
    </div>

    <!-- 主要内容区域 -->
    <div class="export-content">
      <!-- 右侧预览区域 -->
      <div class="preview-panel">
        <div v-if="loading" class="loading-container">
          <div class="loading-spinner"></div>
          <p>Loading data...</p>
        </div>

        <div v-else-if="!hasData" class="no-data-container">
          <el-empty description="No data available for export. Please go back and select a project with data to export." />
        </div>

        <div v-else class="paper-preview">
          <div class="paper-zoom">
            <div class="export-root" :style="dynamicStyles">
              <!-- 纸张内容 -->
              <div class="paper" :class="pageSettings.orientation">
                <!-- 页面头部 -->
                <div class="paper-header">
              <div class="project-title">{{ projectData?.title || 'Untitled Project' }}</div>
              <div class="project-stats">
                <span>Aspect Ratio 16:9</span>
                <span v-if="exportType === 'shooting_plan'">Total Plans: {{ getTotalItems() }}</span>
                <span v-else>Total Shots: {{ getTotalItems() }}</span>
                <span v-if="exportType === 'shooting_plan'">Total Shots: {{ getTotalShots() }}</span>
                <span v-else>Total Duration: {{ getTotalDuration() }}s</span>
              </div>
            </div>

            <!-- 根据类型显示内容 -->
            <div class="paper-content">
              <!-- Storyboard Production - 表格形式 -->
              <div v-if="exportType === 'storyboard_production'" class="exp-table">
                <div class="exp-header" :style="gridStyle">
                  <div class="exp-header-cell">Shot No</div>
                  <div
                    v-for="column in effectiveColumns"
                    :key="column.key"
                    class="exp-header-cell"
                  >
                    {{ column.label }}
                  </div>
                </div>

                <div v-for="lens in lensData" :key="lens.id" class="exp-row" :style="gridStyle">
                  <div class="exp-cell">{{ lens.lens_no }}</div>
                  <div
                    v-for="column in effectiveColumns"
                    :key="column.key"
                    class="exp-cell"
                    :class="{ 'exp-image-cell': column.key === 'storyboard' || column.key === 'reference' }"
                  >
                    <!-- 图片列 -->
                    <template v-if="column.key === 'storyboard'">
                      <img v-if="lens.storyboard_image" :src="lens.storyboard_image" crossorigin="anonymous" :alt="`Shot ${lens.lens_no}`" />
                      <span v-else>None</span>
                    </template>
                    <template v-else-if="column.key === 'reference'">
                      <img v-if="lens.reference_image" :src="lens.reference_image" crossorigin="anonymous" :alt="`Reference ${lens.lens_no}`" />
                      <span v-else>None</span>
                    </template>
                    <!-- 其他列 - 使用正确的字段映射 -->
                    <template v-else>
                      {{ getFieldValue(lens, column.key) }}
                    </template>
                  </div>
                </div>
              </div>

              <!-- Shooting Plan - 所有shot的表格 -->
              <div v-else-if="exportType === 'shooting_plan'" class="exp-table">
                <div class="exp-header" :style="gridStyle">
                  <div class="exp-header-cell">Shot No</div>
                  <div
                    v-for="column in effectiveColumns"
                    :key="column.key"
                    class="exp-header-cell"
                  >
                    {{ column.label }}
                  </div>
                </div>

                <div v-for="lens in lensData" :key="lens.id" class="exp-row" :style="gridStyle">
                  <div class="exp-cell">{{ lens.lens_no }}</div>
                  <div
                    v-for="column in effectiveColumns"
                    :key="column.key"
                    class="exp-cell"
                    :class="{ 'exp-image-cell': column.key === 'storyboard' || column.key === 'reference' }"
                  >
                    <!-- 图片列 -->
                    <template v-if="column.key === 'storyboard'">
                      <img v-if="lens.storyboard_image" :src="lens.storyboard_image" crossorigin="anonymous" :alt="`Shot ${lens.lens_no}`" />
                      <span v-else>None</span>
                    </template>
                    <template v-else-if="column.key === 'reference'">
                      <img v-if="lens.reference_image" :src="lens.reference_image" crossorigin="anonymous" :alt="`Reference ${lens.lens_no}`" />
                      <span v-else>None</span>
                    </template>
                    <!-- 其他列 - 使用正确的字段映射 -->
                    <template v-else>
                      {{ getFieldValue(lens, column.key) }}
                    </template>
                  </div>
                </div>
              </div>

              <!-- Storyboard Preview - 卡片式布局 -->
              <div v-else-if="exportType === 'storyboard_preview'" class="storyboard-cards">
                <div v-for="lens in lensData" :key="lens.id" class="shot-card">
                  <div class="card-header">
                    <span class="shot-title">Shot {{ lens.lens_no }}</span>
                    <span v-if="isInitialLens(lens)" class="initial-badge">Initial</span>
                  </div>

                  <div class="card-image">
                    <img v-if="lens.storyboard_image" :src="lens.storyboard_image" :alt="`Shot ${lens.lens_no}`" />
                    <div v-else class="image-placeholder">
                      <div class="placeholder-content">
                        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20" fill="currentColor" class="upload-icon">
                          <path fill-rule="evenodd" d="M1 5.25A2.25 2.25 0 0 1 3.25 3h13.5A2.25 2.25 0 0 1 19 5.25v9.5A2.25 2.25 0 0 1 16.75 17H3.25A2.25 2.25 0 0 1 1 14.75v-9.5Zm1.5 5.81v3.69c0 .414.336.75.75.75h13.5a.75.75 0 0 0 .75-.75v-2.69l-2.22-2.219a.75.75 0 0 0-1.06 0l-1.91 1.909.47.47a.75.75 0 1 1-1.06 1.06L6.53 8.091a.75.75 0 0 0-1.06 0l-2.97 2.97ZM12 7a1 1 0 1 1-2 0 1 1 0 0 1 2 0Z" clip-rule="evenodd" />
                        </svg>
                        <span class="placeholder-text">Click to add image</span>
                      </div>
                    </div>
                  </div>

                  <div class="card-tags">
                    <span v-if="lens.scenery" class="tag shot-type-tag">{{ lens.scenery }}</span>
                    <span v-if="lens.scenario_expectations" class="tag scenario-tag">{{ lens.scenario_expectations }}</span>
                    <span v-if="lens.movement_mirror" class="tag movement-tag">{{ lens.movement_mirror }}</span>
                  </div>

                  <div class="card-details">
                    <div class="detail-row">
                      <span class="detail-label">Focal Length:</span>
                      <span class="detail-value">{{ lens.focal_length ? lens.focal_length + 'mm' : 'Null' }}</span>
                    </div>
                    <div class="detail-row">
                      <span class="detail-label">Camera Angle:</span>
                      <span class="detail-value">{{ lens.camera_angle || 'Null' }}</span>
                    </div>
                    <div class="detail-row">
                      <span class="detail-label">Duration (seconds):</span>
                      <span class="detail-value">{{ lens.duration_seconds || 0 }}s</span>
                    </div>
                    <div class="detail-row">
                      <span class="detail-label">Sound:</span>
                      <span class="detail-value">{{ lens.sound || 'Null' }}</span>
                    </div>
                    <div class="detail-row">
                      <span class="detail-label">Camera Support:</span>
                      <span class="detail-value">{{ lens.camera_support || 'Null' }}</span>
                    </div>
                  </div>

                  <div class="card-content">
                    <div class="content-section">
                      <span class="content-label">Content:</span>
                      <div class="content-box">
                        <div v-if="lens.content" class="content-text">{{ lens.content }}</div>
                        <div v-else class="no-content">Null</div>
                      </div>
                    </div>

                    <div class="content-section">
                      <span class="content-label">Remark:</span>
                      <div class="content-box">
                        <div v-if="lens.remark && lens.remark !== 'none'" class="remark-text">{{ lens.remark }}</div>
                        <div v-else class="no-content">Null</div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>

            <!-- 页面底部 -->
            <div class="paper-footer">
              <div class="footer-left">
                <span class="logo">SLens</span>
              </div>
              <div class="footer-right">
                <span>{{ projectData?.title || 'Untitled Project' }} · {{ getExportTypeLabel() }} · 1</span>
              </div>
            </div>
              </div>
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

.export_main_content {
  min-height: 100%;
  background: #f5f6f8;
  border-radius: 15px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
  overflow: hidden;               /* clip inner corners to match parent radius */
  display: flex;                  /* create column layout for header/body/footer */
  flex-direction: column;
}
.export_head {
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
h2 {
  margin: 0;
}

.header-left h2 {
  margin: 0;
  color: #333;
  font-size: 1.5rem;
}

.header-right {
  color: #666;
  font-weight: 500;
}

.export-content {
  flex: 1;
  display: flex;
  gap: 1rem;
  padding: 1rem;
  overflow: hidden;
}

.preview-panel {
  flex: 1;
  background: #f5f5f5;
  border-radius: 8px;
  box-shadow: 0 2px 8px rgba(0,0,0,0.1);
  display: flex;
  flex-direction: column;
  overflow: hidden;
  padding: 2rem;
}

.paper-container {
  flex: 1;
  overflow-y: auto;
  display: flex;
  justify-content: center;
  align-items: flex-start;
  padding: 1rem;
}

.paper {
  background: white;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.15);
  border-radius: 8px;
  padding: 1.5rem;
  margin: 0.5rem;
  min-height: 70vh;
  width: 100%;
  display: flex;
  flex-direction: column;
}

.paper.landscape {
  width: 100%;
  max-width: 1400px; /* 横向：更宽 */
  min-width: 1200px; /* 确保能容纳所有列 */
  aspect-ratio: 16/9; /* 16:9 宽高比 */
}

.paper.portrait {
  width: 60%;
  max-width: 600px; /* 纵向：更窄 */
  min-width: 400px;
  aspect-ratio: 9/16; /* 9:16 宽高比 */
}

/* Storyboard Preview 特殊处理 - 总是使用合适的宽度 */
.paper:has(.storyboard-cards) {
  width: 100%;
  max-width: none;
  min-width: auto;
  aspect-ratio: auto;
}

.paper:has(.storyboard-cards).landscape {
  max-width: 1600px;
}

.paper:has(.storyboard-cards).portrait {
  max-width: 800px;
}

.paper-header {
  text-align: center;
  margin-bottom: 2rem;
  padding-bottom: 1rem;
  border-bottom: 2px solid #f59fc2;
}

.project-title {
  font-size: 2rem;
  font-weight: bold;
  color: #333;
  margin-bottom: 0.5rem;
}

.project-stats {
  display: flex;
  justify-content: center;
  gap: 2rem;
  color: #666;
  font-size: 1rem;
}

.paper-content {
  flex: 1;
  margin-bottom: 2rem;
  overflow-x: auto;
  overflow-y: visible; /* 确保内容不会被垂直裁剪 */
}

.paper-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding-top: 1rem;
  border-top: 1px solid #e9ecef;
  color: #666;
  font-size: 0.9rem;
}

.logo {
  font-weight: bold;
  color: #f59fc2;
}

/* 只影响导出区 */
.export-root {
  /* 软隔离：把继承影响降到最低 */
  font-family: inherit;
  line-height: 1.5;
  color: #333;
  -webkit-print-color-adjust: exact;
  print-color-adjust: exact;

  /* 定义CSS变量默认值 */
  --text-size: 12px;
  --image-height: 50px;
  --card-text-size: 0.9rem;
  --card-image-height: 200px;
}

/* 关键：任何遗留的 .table-row/.table-header 等都无效化 */
.export-root .table-header,
.export-root .table-row,
.export-root .header-cell,
.export-root .cell {
  all: unset;
}

/* 导出表格命名空间 */
.export-root .exp-table {
  width: 100%;
  overflow-x: auto;
}

.export-root .exp-header,
.export-root .exp-row {
  display: grid !important;    /* 强制网格，压过外部样式 */
  gap: 0;
  align-items: stretch;
  box-sizing: border-box;
}

.export-root .exp-header {
  background: #f8f9fa;
  margin-bottom: 1px;
}

.export-root .exp-header-cell {
  padding: 10px 6px;
  background: #f59fc2;
  color: #fff;
  font-weight: 700;
  text-align: center;
  white-space: nowrap;
  box-sizing: border-box;
  border-right: 1px solid #e9ecef;
  font-size: 12px;
}

.export-root .exp-header-cell:last-child {
  border-right: none;
}

.export-root .exp-row {
  margin-bottom: 0;
}

.export-root .exp-cell {
  padding: 8px 6px;
  background: #fff;
  border-right: 1px solid #e9ecef;
  border-bottom: 1px solid #e9ecef;
  font-size: var(--text-size, 12px);
  text-align: center;
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 44px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  box-sizing: border-box;
}

.export-root .exp-cell:last-child {
  border-right: none;
}

.export-root .exp-image-cell {
  padding: 6px;
}

.export-root .exp-image-cell img {
  width: 100%;
  height: var(--image-height, 50px);
  object-fit: cover;
  border-radius: 4px;
  display: block;
  border: 1px solid #e9ecef;
}

.export-root .exp-image-cell span {
  color: #999;
  font-style: italic;
  font-size: 11px;
}

/* 预览容器样式 */
.paper-preview {
  height: 80vh;
  display: flex;
  align-items: flex-start;
  justify-content: center;
  overflow: auto;
  background: #f5f5f5;
  padding: 16px;
}

.paper-zoom {
  transform-origin: top center;
  transition: transform 0.2s ease;
  min-width: fit-content;
}

/* 固定纸张内在尺寸（A4基准） */
.paper.landscape {
  width: 1123px;  /* A4横向：1123×794 */
  min-height: 794px;
}

.paper.portrait {
  width: 794px;   /* A4纵向：794×1123 */
  min-height: 1123px;
}

/* 导出表格样式优化 */
.export-root .exp-table {
  width: 100%;
  overflow-x: auto;
  min-width: 100%;
}

.export-root .exp-header,
.export-root .exp-row {
  display: grid !important;
  gap: 0;
  align-items: stretch;
  box-sizing: border-box;
}

/* 计划表格样式 */
.plan-section {
  margin-bottom: 3rem;
}

.plan-header {
  background: #f8f9fa;
  padding: 1rem;
  border-radius: 8px;
  margin-bottom: 1rem;
  display: flex;
  align-items: center;
  gap: 1rem;
}

.plan-order {
  background: #f59fc2;
  color: white;
  padding: 0.5rem 1rem;
  border-radius: 20px;
  font-weight: bold;
  font-size: 0.9rem;
}

.plan-name {
  font-size: 1.2rem;
  font-weight: bold;
  color: #333;
}

/* 故事板卡片样式 */
.storyboard-cards {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 2rem;
  padding: 1rem 0;
  align-items: start;
}

/* 在纵向模式下调整网格 */
.paper.portrait .storyboard-cards {
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 1.5rem;
}

.shot-card {
  background: white;
  border-radius: 12px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
  border: 1px solid #e5e7eb;
  overflow: hidden;
  transition: all 0.3s ease;
  font-size: var(--card-text-size, 0.9rem);
}

.shot-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.15);
}

.card-header {
  padding: 1rem;
  background: #f8f9fa;
  display: flex;
  justify-content: space-between;
  align-items: center;
  border-bottom: 1px solid #e9ecef;
}

.shot-title {
  font-size: 1.1rem;
  font-weight: bold;
  color: #333;
}

.initial-badge {
  background: #fbbf24;
  color: #92400e;
  padding: 0.2rem 0.6rem;
  border-radius: 12px;
  font-size: 0.8rem;
  font-weight: 600;
}

.card-image {
  width: 100%;
  height: var(--card-image-height, 200px);
  background: #f8f9fa;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
}

.card-image img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.image-placeholder {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #f8fafc, #f1f5f9);
}

.placeholder-content {
  text-align: center;
  color: #94a3b8;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
}

.upload-icon {
  width: 3rem;
  height: 3rem;
  margin-bottom: 0.5rem;
}

.placeholder-text {
  font-size: 0.9rem;
  font-weight: 500;
}

.card-tags {
  padding: 1rem;
  display: flex;
  gap: 0.5rem;
  flex-wrap: wrap;
}

.tag {
  padding: 0.3rem 0.8rem;
  border-radius: 12px;
  font-size: 0.8rem;
  font-weight: 500;
  color: white;
}

.shot-type-tag {
  background: linear-gradient(135deg, #f59fc2, #f472b6);
}

.scenario-tag {
  background: linear-gradient(135deg, #a78bfa, #8b5cf6);
}

.movement-tag {
  background: linear-gradient(135deg, #60a5fa, #3b82f6);
}

.card-details {
  padding: 1rem;
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.detail-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0.3rem 0;
}

.detail-label {
  font-size: 0.9rem;
  color: #6c757d;
  font-weight: 500;
}

.detail-value {
  font-size: 0.9rem;
  color: #333;
}

.card-content {
  padding: 1rem;
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.content-section {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.content-label {
  font-size: 0.9rem;
  color: #6c757d;
  font-weight: 500;
}

.content-box {
  border: 1px solid #e9ecef;
  border-radius: 6px;
  padding: 0.8rem;
  background: #f8f9fa;
  min-height: 3rem;
  display: flex;
  align-items: center;
}

.content-text {
  font-size: 0.9rem;
  color: #333;
  line-height: 1.4;
}

.no-content {
  font-size: 0.9rem;
  color: #adb5bd;
  font-style: italic;
}

.remark-text {
  font-size: 0.85rem;
  color: #6c757d;
  line-height: 1.3;
}

.loading-container {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 100%;
  gap: 1rem;
}

.loading-spinner {
  width: 40px;
  height: 40px;
  border: 4px solid #f3f3f3;
  border-top: 4px solid #f59fc2;
  border-radius: 50%;
  animation: spin 1s linear infinite;
}

@keyframes spin {
  0% { transform: rotate(0deg); }
  100% { transform: rotate(360deg); }
}

.no-data-container {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 100%;
  gap: 1rem;
  color: #666;
}

.preview-content {
  padding: 1.5rem;
  height: 100%;
  overflow-y: auto;
}

.preview-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 1rem;
  padding-bottom: 1rem;
  border-bottom: 1px solid #e9ecef;
}

.preview-header h3 {
  margin: 0;
  color: #333;
}

.preview-stats {
  display: flex;
  gap: 1rem;
  color: #666;
  font-size: 0.9rem;
}

.preview-message {
  background: #e3f2fd;
  padding: 1rem;
  border-radius: 6px;
  margin-bottom: 1.5rem;
  color: #1976d2;
  font-size: 0.9rem;
}

.preview-data {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.storyboard-preview {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(250px, 1fr));
  gap: 1rem;
}

.preview-shot {
  border: 1px solid #e9ecef;
  border-radius: 8px;
  padding: 1rem;
  background: #f8f9fa;
}

.shot-header {
  font-weight: bold;
  color: #f59fc2;
  margin-bottom: 0.5rem;
}

.shot-info {
  display: flex;
  gap: 1rem;
  margin-bottom: 0.5rem;
  font-size: 0.9rem;
  color: #666;
}

.shot-content {
  font-size: 0.9rem;
  color: #333;
}

.production-preview {
  overflow-x: auto;
}

.preview-table {
  display: grid;
  grid-template-columns: 80px 120px 100px 1fr;
  gap: 1rem;
  min-width: 600px;
}

.table-header {
  display: contents;
}

.table-header span {
  font-weight: bold;
  color: #333;
  padding: 0.5rem;
  background: #f8f9fa;
  border-radius: 4px;
}

.table-row {
  display: contents;
}

.table-row span {
  padding: 0.5rem;
  border-bottom: 1px solid #e9ecef;
  font-size: 0.9rem;
}

.plans-preview {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.preview-plan {
  border: 1px solid #e9ecef;
  border-radius: 8px;
  padding: 1rem;
  background: #f8f9fa;
}

.plan-header {
  font-weight: bold;
  color: #f59fc2;
  margin-bottom: 0.5rem;
}

.plan-info {
  display: flex;
  gap: 1rem;
  font-size: 0.9rem;
  color: #666;
}

/* 滚动条样式 */
.scrollable-columns::-webkit-scrollbar {
  width: 8px;
  height: 8px;
}

.scrollable-columns::-webkit-scrollbar-track {
  background: #f1f1f1;
  border-radius: 4px;
}

.scrollable-columns::-webkit-scrollbar-thumb {
  background: #c1c1c1;
  border-radius: 4px;
}

.scrollable-columns::-webkit-scrollbar-thumb:hover {
  background: #a8a8a8;
}

/* 响应式设计 */
@media (max-width: 1200px) {
  .shot-table-container {
    max-height: 70vh;
  }

  .fixed-header {
    grid-template-columns: 60px;
  }

  .fixed-row {
    grid-template-columns: 60px;
  }

  .scrollable-header {
    min-width: 1000px;
  }

  .scrollable-row {
    min-width: 1000px;
  }

  .header-cell,
  .cell {
    padding: 8px 6px;
    font-size: 11px;
    min-width: 80px;
  }

  .image-cell {
    min-width: 100px;
  }

  .image-preview,
  .image-placeholder {
    height: 50px;
  }
}

@media (max-width: 768px) {
  .export-content {
    flex-direction: column;
  }

  .preview-header {
    flex-direction: column;
    align-items: flex-start;
    gap: 0.5rem;
  }

  .shot-table-container {
    margin: 10px;
    max-height: 60vh;
  }

  .fixed-header {
    grid-template-columns: 50px;
  }

  .fixed-row {
    grid-template-columns: 50px;
  }

  .scrollable-header {
    min-width: 800px;
  }

  .scrollable-row {
    min-width: 800px;
  }

  .header-cell,
  .cell {
    padding: 6px 4px;
    font-size: 10px;
    min-width: 70px;
  }

  .image-cell {
    min-width: 80px;
  }

  .image-preview,
  .image-placeholder {
    height: 40px;
  }

  .lens-no-text {
    font-size: 11px;
  }

  .initial-badge {
    font-size: 8px;
    padding: 1px 3px;
  }
}

@media print {
  .export_main_content { box-shadow: none; background: #fff; }
  .preview-panel { padding: 0; box-shadow: none; background: #fff; }
  .paper { box-shadow: none; margin: 0; }
  .paper.landscape { size: A4 landscape; }
  .paper.portrait { size: A4 portrait; }
}
</style>
