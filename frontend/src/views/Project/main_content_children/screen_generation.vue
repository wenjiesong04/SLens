<script setup lang="ts">
import { ref, watch, computed, onBeforeUnmount, onMounted } from 'vue'
// @ts-ignore (Element Plus global message)
import { ElMessage, ElMessageBox } from 'element-plus'
import { post, get } from '@/utils/http'
import { useUserStore } from '@/stores/user'
import { onBeforeRouteLeave } from 'vue-router'

const userStore = useUserStore()

// Text input
const textarea = ref('')

// Select models
const styleValue = ref<string | null>(null)
const layoutValue = ref<string | null>(null)
const shotTypeValue = ref<string | null>(null)
const cameraAngleValue = ref<string | null>(null)
const imageOrientation = ref<string>('landscape') // 图像方向

// Generation state
const isGenerating = ref(false)
const generatedImages = ref<any[]>([])
const shotsData = ref<any[]>([])
const skeletonLoading = ref(false)
const skeletonCount = ref(1) // 骨架屏数量

// 页面离开确认
const hasGeneratedImages = computed(() => generatedImages.value.length > 0)

// 页面离开前的确认
const beforeUnloadHandler = (event: BeforeUnloadEvent) => {
  if (hasGeneratedImages.value) {
    event.preventDefault()
    event.returnValue = 'You have generated images that will be lost if you leave this page. Are you sure you want to leave?'
    return 'You have generated images that will be lost if you leave this page. Are you sure you want to leave?'
  }
}

// 路由离开前的确认
const beforeRouteLeave = async () => {
  if (hasGeneratedImages.value) {
    try {
      await ElMessageBox.confirm(
        'Are you sure you want to leave this page?',
        'Confirm Navigation',
        {
          confirmButtonText: 'Leave',
          cancelButtonText: 'Stay',
          type: 'info',
          distinguishCancelAndClose: true,
          customClass: 'leave-confirm-dialog',
          dangerouslyUseHTMLString: true,
          message: `
            <div style="display: flex; align-items: flex-start; gap: 12px;">
              <div style="width: 24px; height: 24px; background: #f56c6c; border-radius: 50%; display: flex; align-items: center; justify-content: center; flex-shrink: 0; margin-top: 2px;">
                <span style="color: white; font-size: 14px; font-weight: bold;">!</span>
              </div>
              <div style="flex: 1;">
                <div style="font-size: 16px; font-weight: 600; color: #303133; margin-bottom: 8px;">
                  Are you sure you want to leave this page?
                </div>
                <div style="font-size: 14px; color: #606266; line-height: 1.5;">
                  All generated images will be lost and you will be redirected to the previous page.
                </div>
              </div>
            </div>
          `
        }
      )
      return true
    } catch {
      return false
    }
  }
  return true
}

// Vue Router 导航守卫
onBeforeRouteLeave(async (to, from) => {
  console.log('🚨 Navigation guard triggered!')
  console.log('📊 hasGeneratedImages:', hasGeneratedImages.value)
  console.log('📊 generatedImages.length:', generatedImages.value.length)
  console.log('📊 generatedImages:', generatedImages.value)
  console.log('🎯 Navigating to:', to.path)
  
  if (hasGeneratedImages.value) {
    console.log('⚠️ Blocking navigation - has generated images')
    try {
      await ElMessageBox.confirm(
        'Are you sure you want to leave this page?',
        'Confirm Navigation',
        {
          confirmButtonText: 'Leave',
          cancelButtonText: 'Stay',
          type: 'info',
          distinguishCancelAndClose: true,
          customClass: 'leave-confirm-dialog',
          dangerouslyUseHTMLString: true,
          message: `
            <div style="display: flex; align-items: flex-start; gap: 12px;">
              <div style="width: 24px; height: 24px; background: #f56c6c; border-radius: 50%; display: flex; align-items: center; justify-content: center; flex-shrink: 0; margin-top: 2px;">
                <span style="color: white; font-size: 14px; font-weight: bold;">!</span>
              </div>
              <div style="flex: 1;">
                <div style="font-size: 16px; font-weight: 600; color: #303133; margin-bottom: 8px;">
                  Are you sure you want to leave this page?
                </div>
                <div style="font-size: 14px; color: #606266; line-height: 1.5;">
                  All generated images will be lost and you will be redirected to the previous page.
                </div>
              </div>
            </div>
          `
        }
      )
      console.log('✅ User confirmed leaving - clearing images')
      // 用户确认离开，清除生成状态
      generatedImages.value = []
      shotsData.value = []
    } catch {
      console.log('❌ User cancelled leaving - blocking navigation')
      // 用户取消离开，阻止导航
      return false
    }
  } else {
    console.log('✅ No generated images - allowing navigation')
  }
  return true
})

// 生命周期钩子
onMounted(() => {
  window.addEventListener('beforeunload', beforeUnloadHandler)
  
  // 恢复保存的生成图片
  const savedImages = sessionStorage.getItem('generated_images')
  if (savedImages) {
    try {
      const parsedImages = JSON.parse(savedImages)
      if (Array.isArray(parsedImages) && parsedImages.length > 0) {
        generatedImages.value = parsedImages
        ElMessage.info(`Restored ${parsedImages.length} previously generated images`)
      }
    } catch (error) {
      console.error('Failed to restore saved images:', error)
      sessionStorage.removeItem('generated_images')
    }
  }
})

onBeforeUnmount(() => {
  window.removeEventListener('beforeunload', beforeUnloadHandler)
})

// Options
const styleOptions = [
  { value: 'realistic', label: 'Realistic' },
  { value: 'anime', label: 'Anime' },
  { value: 'comic', label: 'Comic' },
  { value: 'sketch', label: 'Pencil Sketch' },
  { value: 'watercolor', label: 'Watercolor' }
]

const layoutOptions = [
  { value: 'single', label: 'Single Panel' },
  { value: 'strip-3', label: '3-Panel Strip' },
  { value: 'grid-2x2', label: '2×2 Grid' },
  { value: 'split-horizontal', label: 'Split Horizontal' },
  { value: 'split-vertical', label: 'Split Vertical' }
]

// From DB enums
const shotTypeOptions = [
  { value: 'ECU', label: 'Extreme Close-Up (ECU)' },
  { value: 'CU',  label: 'Close-Up (CU)' },
  { value: 'MCU', label: 'Medium Close-Up (MCU)' },
  { value: 'MCS', label: 'Medium Close Shot (MCS)' },
  { value: 'MS',  label: 'Medium Shot (MS)' },
  { value: 'MFS', label: 'Medium Full Shot (MFS)' },
  { value: 'MLS', label: 'Medium Long Shot (MLS)' },
  { value: 'LS',  label: 'Long Shot (LS)' },
  { value: 'ELS', label: 'Extreme Long Shot (ELS)' }
]

const cameraAngleOptions = [
  { value: 'EYE',   label: 'Eye Level' },
  { value: 'HIGH',  label: 'High Angle' },
  { value: 'LOW',   label: 'Low Angle' },
  { value: 'DUTCH', label: 'Dutch Angle' },
  { value: 'OTS',   label: 'Over-the-Shoulder (OTS)' },
  { value: 'BIRD',  label: 'Bird\'s-eye / Overhead' }
]

const imageOrientationOptions = [
  { value: 'landscape', label: 'Landscape (1280×720)' },
  { value: 'portrait', label: 'Portrait (720×960)' }
]

// Auto-detect image count from text (optional future use)
const images = ref(1)
const MAX_IMAGES = 6
function cnWordToNumber(word: string): number | null {
  // 支持：一二三四五六七八九十两，及组合（十一、二十、二十三）
  const map: Record<string, number> = { '零':0,'〇':0,'一':1,'二':2,'两':2,'三':3,'四':4,'五':5,'六':6,'七':7,'八':8,'九':9,'十':10 }
  let total = 0
  if (!word) return null
  // 单个“十”表示10
  if (word === '十') return 10
  // 处理类似“二十”、“二十三”、“十七”
  const tenIndex = word.indexOf('十')
  if (tenIndex >= 0) {
    const tens = tenIndex === 0 ? 1 : (map[word[0]] ?? 0)
    const ones = tenIndex < word.length - 1 ? (map[word[tenIndex + 1]] ?? 0) : 0
    total = tens * 10 + ones
    return total || null
  }
  // 单字数字
  if (word.length === 1) return map[word] ?? null
  // 回退：逐字累加（不严谨，但够用在 1~99 内）
  for (const ch of word) {
    if (map[ch] == null) return null
    total = total * 10 + map[ch]
  }
  return total || null
}

function enWordToNumber(word: string): number | null {
  const map: Record<string, number> = {
    'zero':0,'one':1,'a':1,'an':1,'two':2,'three':3,'four':4,'five':5,'six':6,'seven':7,'eight':8,'nine':9,'ten':10,
    'eleven':11,'twelve':12,'thirteen':13,'fourteen':14,'fifteen':15,'sixteen':16,'seventeen':17,'eighteen':18,'nineteen':19,
    'twenty':20
  }
  const n = map[word.toLowerCase()]
  return typeof n === 'number' ? n : null
}

function parseImagesCount(text: string): number | null {
  if (!text) return null
  // 1) 阿拉伯数字
  const m1 = text.match(/(?:生成|出|产|render|generate|make|need|want)?\s*(\d{1,2})\s*(?:张|幅|图|images?|photos?|pictures?|pics?|shots?|frames?|panels?|stills?)/i)
  if (m1) {
    const n = parseInt(m1[1], 10)
    if (Number.isFinite(n)) return Math.max(1, Math.min(n, MAX_IMAGES))
  }
  // 2) 中文数字
  const m2 = text.match(/(?:生成|出|产)?\s*([一二三四五六七八九十两〇零]{1,3})\s*(?:张|幅|图)/i)
  if (m2) {
    const n = cnWordToNumber(m2[1])
    if (n != null) return Math.max(1, Math.min(n, MAX_IMAGES))
  }
  // 3) 英文数字词
  const m3 = text.match(/\b(one|a|an|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty)\b\s*(?:images?|photos?|pictures?|pics?|shots?|frames?|panels?|stills?)/i)
  if (m3) {
    const n = enWordToNumber(m3[1])
    if (n != null) return Math.max(1, Math.min(n, MAX_IMAGES))
  }
  return null
}
watch(textarea, (t) => {
  const n = parseImagesCount(t || '')
  if (!imagesTouched.value && n != null) images.value = n
})

// 监听生成图片变化，自动保存到sessionStorage
watch(generatedImages, (newImages) => {
  if (newImages && newImages.length > 0) {
    try {
      sessionStorage.setItem('generated_images', JSON.stringify(newImages))
    } catch (error) {
      console.error('Failed to save images to sessionStorage:', error)
    }
  } else {
    // 如果没有图片，清除sessionStorage
    sessionStorage.removeItem('generated_images')
  }
}, { deep: true })

// --- Imported filename + images override tracking ---
const importedFileName = ref<string | null>(null)
const imagesTouched = ref(false)
const onImagesManualChange = () => { 
  imagesTouched.value = true
  // 检查是否超过最大限制
  if (images.value > MAX_IMAGES) {
    ElMessage.warning(`Maximum ${MAX_IMAGES} images allowed. Value will be adjusted to ${MAX_IMAGES}.`)
    images.value = MAX_IMAGES
  }
}

function parseShotsCount(text: string): number | null {
  // Count lines that look like "Shot 1", "1.", "1) ..." as separate shots
  const lines = (text || '').split(/\r?\n/).map(l => l.trim()).filter(Boolean)
  let count = 0
  for (const l of lines) {
    if (/^(shot\s*\d+)\b/i.test(l) || /^(\d+[\.\)])\s/.test(l)) count++
  }
  return count > 0 ? Math.min(count, MAX_IMAGES) : null
}

// --- Script import (click-to-upload + drag-and-drop) ---
const fileInputRef = ref<HTMLInputElement | null>(null)
const isDragging = ref(false)

const ACCEPTED_TYPES = [
  'text/plain', 'text/markdown', 'text/x-markdown', 'text/rtf',
  'application/x-subrip', 'text/vtt'
]
const ACCEPTED_EXT = ['.txt', '.md', '.rtf', '.srt', '.vtt']

function openFilePicker() {
  fileInputRef.value?.click()
}

function isAcceptable(file: File) {
  const okType = ACCEPTED_TYPES.includes(file.type) || file.type === ''
  const okExt = ACCEPTED_EXT.some(ext => file.name.toLowerCase().endsWith(ext))
  return okType || okExt
}

function readTextFile(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(String(reader.result ?? ''))
    reader.onerror = () => reject(reader.error)
    reader.readAsText(file)
  })
}

async function handleFiles(files: FileList | null) {
  if (!files || !files.length) return
  const file = files[0]
  if (!isAcceptable(file)) {
    ElMessage?.warning?.('Unsupported file type. Please use .txt/.md/.rtf/.srt/.vtt')
    return
  }
  try {
    const text = await readTextFile(file)
    textarea.value = text
    importedFileName.value = file.name
    // auto-detect images count from text if user hasn't changed it manually
    if (!imagesTouched.value) {
      const autoN = parseImagesCount(text) ?? parseShotsCount(text)
      if (autoN != null) images.value = autoN
    }
    ElMessage?.success?.(`Imported: ${file.name}`)
  } catch (e) {
    console.error(e)
    ElMessage?.error?.('Failed to read the file')
  }
}

function onFileInputChange(e: Event) {
  const target = e.target as HTMLInputElement
  handleFiles(target.files)
  // reset so selecting the same file again re-triggers change
  if (target) target.value = ''
}

function onDragOver(e: DragEvent) {
  e.preventDefault()
  e.stopPropagation()
  isDragging.value = true
}
function onDragLeave(e: DragEvent) {
  e.preventDefault()
  e.stopPropagation()
  isDragging.value = false
}
function onDrop(e: DragEvent) {
  e.preventDefault()
  e.stopPropagation()
  isDragging.value = false
  const dt = e.dataTransfer
  handleFiles(dt?.files ?? null)
}

// 合并的生成函数 - 根据设置决定生成单张还是多张
const generateImages = async () => {
  if (!textarea.value.trim()) {
    ElMessage.warning('Please enter a scene description')
    return
  }

  if (isGenerating.value) {
    return
  }

  // 检查是否超过最大图片数量
  if (images.value > MAX_IMAGES) {
    ElMessage.warning(`Maximum ${MAX_IMAGES} images allowed. Your request for ${images.value} images will be limited to ${MAX_IMAGES} images.`)
    images.value = MAX_IMAGES
  }

  // 获取用户信息以检查权限
  const userStore = useUserStore()
  const isSuperUser = userStore.user?.permissions === 1
  
  // 二次确认弹窗
  const confirmResult = await ElMessageBox.confirm(
    `Are you sure you want to generate ${images.value} image${images.value > 1 ? 's' : ''}?\n\n` +
    `Generation Settings:\n` +
    `• Images: ${images.value}\n` +
    `• Style: ${styleValue.value || 'sketch'}\n` +
    `• Layout: ${layoutValue.value || 'single'}\n` +
    `• Shot Type: ${shotTypeValue.value || 'MS'}\n` +
    `• Camera Angle: ${cameraAngleValue.value || 'EYE'}\n` +
    `• Image Orientation: ${imageOrientation.value === 'landscape' ? 'Landscape (1280×720)' : 'Portrait (720×960)'}\n\n` +
    (isSuperUser 
      ? `🎉 Super User: No points will be deducted!` 
      : `This will cost 100 points per image (${images.value * 100} points total).`) +
    `\n\n⚠️ Important: Generated images will be lost if you leave this page. Please download them before navigating away.`,
    'Confirm Image Generation',
    {
      confirmButtonText: 'Generate',
      cancelButtonText: 'Cancel',
      type: 'info',
      dangerouslyUseHTMLString: false,
      customClass: 'generation-confirm-dialog'
    }
  ).catch(() => false)

  if (!confirmResult) {
    return
  }

  // 根据images数量决定生成策略
  if (images.value === 1) {
    await generateSingleImage()
  } else {
    await generateStoryboardImages()
  }
}

// 刷新用户点数
const refreshUserBalance = async () => {
  try {
    const user = userStore.user
    if (user && user.user_id) {
      const res = await get(`/slens/user/balance?user_id=${user.user_id}`)
      if (res.code === 200) {
        // 更新用户store中的用户数据，触发响应式更新
        const updatedUser = {
          ...user,
          balance_count: res.data.balance_count,
          permissions: res.data.permissions
        }
        userStore.saveUser(updatedUser)
        console.log('✅ User balance refreshed:', res.data.balance_count)
      }
    }
  } catch (error) {
    console.error('Failed to refresh user balance:', error)
  }
}

// 生成故事板图像
const generateStoryboardImages = async () => {
  if (!textarea.value.trim()) {
    ElMessage.warning('Please enter a scene description')
    return
  }

  if (isGenerating.value) {
    return
  }

  try {
    isGenerating.value = true
    skeletonLoading.value = true
    skeletonCount.value = images.value // 设置骨架屏数量
    generatedImages.value = [] // 清空之前的结果
    ElMessage.info('Generating storyboard images...')

    const requestData = {
      prompt: textarea.value.trim(),
      generation_settings: {
        style: styleValue.value || 'sketch',
        layout: layoutValue.value || 'single',
        shot_type: shotTypeValue.value || 'MS',
        camera_angle: cameraAngleValue.value || 'EYE',
        images: images.value,
        image_orientation: imageOrientation.value
      }
    }

    const response = await post('/slens/api/generate_storyboard_images', requestData)
    
    if (response.code === 200) {
      generatedImages.value = response.data.generated_images || []
      shotsData.value = response.data.shots_data || []
      skeletonLoading.value = false // 隐藏骨架屏
      
      // 刷新用户点数
      await refreshUserBalance()
      
      // 生成完成提醒
      const imageCount = generatedImages.value.length
      ElMessage.success({
        message: `Successfully generated ${imageCount} storyboard image${imageCount > 1 ? 's' : ''}! Don't forget to download them before leaving this page.`,
        duration: 5000,
        showClose: true
      })
    } else if (response.code === 403) {
      ElMessage.error(response.message || 'Insufficient balance or permission denied')
      skeletonLoading.value = false
    } else {
      ElMessage.error(response.message || 'Failed to generate images')
      skeletonLoading.value = false
    }
  } catch (error: any) {
    console.error('Error generating storyboard images:', error)
    
    // 显示更详细的错误信息
    let errorMessage = 'Failed to generate images. Please try again.'
    if (error.response?.data?.message) {
      errorMessage = error.response.data.message
    } else if (error.message) {
      errorMessage = error.message
    }
    
    ElMessage.error(errorMessage)
    skeletonLoading.value = false
  } finally {
    isGenerating.value = false
  }
}

// 生成单张图像
const generateSingleImage = async () => {
  if (!textarea.value.trim()) {
    ElMessage.warning('Please enter a scene description')
    return
  }

  if (isGenerating.value) {
    return
  }

  try {
    isGenerating.value = true
    skeletonLoading.value = true
    skeletonCount.value = 1 // 单张图像
    generatedImages.value = [] // 清空之前的结果
    ElMessage.info('Generating image...')

    const requestData = {
      prompt: textarea.value.trim(),
      style: styleValue.value || 'sketch',
      shot_type: shotTypeValue.value || 'MS',
      camera_angle: cameraAngleValue.value || 'EYE',
      image_orientation: imageOrientation.value
    }

    const response = await post('/slens/api/generate_single_image', requestData)
    
    if (response.code === 200) {
      // 将单张图像添加到结果中
      generatedImages.value = [{
        shot_no: 1,
        image_url: response.data.image_url,
        shot_data: {
          description: textarea.value.trim(),
          style: styleValue.value || 'sketch'
        }
      }]
      skeletonLoading.value = false // 隐藏骨架屏
      
      // 刷新用户点数
      await refreshUserBalance()
      
      // 生成完成提醒
      ElMessage.success({
        message: 'Successfully generated 1 image! Don\'t forget to download it before leaving this page.',
        duration: 5000,
        showClose: true
      })
    } else if (response.code === 403) {
      ElMessage.error(response.message || 'Insufficient balance or permission denied')
      skeletonLoading.value = false
    } else {
      ElMessage.error(response.message || 'Failed to generate image')
      skeletonLoading.value = false
    }
  } catch (error: any) {
    console.error('Error generating image:', error)
    
    // 显示更详细的错误信息
    let errorMessage = 'Failed to generate image. Please try again.'
    if (error.response?.data?.message) {
      errorMessage = error.response.data.message
    } else if (error.message) {
      errorMessage = error.message
    }
    
    ElMessage.error(errorMessage)
    skeletonLoading.value = false
  } finally {
    isGenerating.value = false
  }
}

// 下载图像
const downloadImage = async (imageUrl: string, filename: string) => {
  try {
    await ElMessageBox.confirm(
      `Are you sure you want to download "${filename}"?`,
      'Confirm Download',
      {
        confirmButtonText: 'Download',
        cancelButtonText: 'Cancel',
        type: 'info',
        customClass: 'download-confirm-dialog'
      }
    )
    
    // 用户确认后执行下载
    const link = document.createElement('a')
    link.href = imageUrl
    link.download = filename
    link.target = '_blank' // 在新标签页打开，避免浏览器阻止
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    
    ElMessage({
      type: 'success',
      message: `Download started: ${filename}`,
    })
  } catch {
    ElMessage({
      type: 'info',
      message: 'Download canceled',
    })
  }
}

// 下载所有图像
const downloadAllImages = async () => {
  if (generatedImages.value.length === 0) {
    ElMessage.warning('No images to download')
    return
  }

  try {
    await ElMessageBox.confirm(
      `Are you sure you want to download all ${generatedImages.value.length} images?`,
      'Confirm Download All',
      {
        confirmButtonText: 'Download All',
        cancelButtonText: 'Cancel',
        type: 'info',
        customClass: 'download-confirm-dialog'
      }
    )
    
    // 用户确认后执行批量下载
    generatedImages.value.forEach((image, index) => {
      const filename = `storyboard_shot_${image.shot_no || index + 1}.jpg`
      const link = document.createElement('a')
      link.href = image.image_url
      link.download = filename
      link.target = '_blank'
      document.body.appendChild(link)
      link.click()
      document.body.removeChild(link)
    })
    
    ElMessage({
      type: 'success',
      message: `Started downloading ${generatedImages.value.length} images`,
    })
    
    // 下载完成后清除离开确认状态
    setTimeout(() => {
      generatedImages.value = []
      shotsData.value = []
      ElMessage.info('Images downloaded successfully! You can now safely navigate away from this page.')
    }, 2000)
  } catch {
    ElMessage({
      type: 'info',
      message: 'Download canceled',
    })
  }
}

// 清除生成结果
const clearGeneratedImages = async () => {
  if (generatedImages.value.length === 0) {
    return
  }
  
  try {
    await ElMessageBox.confirm(
      'Are you sure you want to clear all generated images? This action cannot be undone.',
      'Clear Images',
      {
        confirmButtonText: 'Clear',
        cancelButtonText: 'Cancel',
        type: 'info'
      }
    )
    
    generatedImages.value = []
    shotsData.value = []
    ElMessage.success('Images cleared successfully!')
  } catch {
    // 用户取消操作
  }
}

// 计算属性：检查用户权限和点数
const canGenerate = computed(() => {
  const user = userStore.user
  if (!user) return false
  
  // 超级用户可以无限生成
  if (user.permissions === 1) return true
  
  // 普通用户需要检查点数
  return (user.balance_count || 0) >= 100
})

const userBalanceText = computed(() => {
  const user = userStore.user
  if (!user) return 'Loading...'
  
  if (user.permissions === 1) {
    return 'Super User (Unlimited)'
  }
  
  return `Balance: ${user.balance_count || 0} points`
})

// 图像加载错误处理
const handleImageError = (event: Event) => {
  const img = event.target as HTMLImageElement
  const originalSrc = img.src
  
  // 如果是mock URL，显示占位图片
  if (originalSrc.startsWith('mock://')) {
    img.src = 'data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMjAwIiBoZWlnaHQ9IjIwMCIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj48cmVjdCB3aWR0aD0iMTAwJSIgaGVpZ2h0PSIxMDAlIiBmaWxsPSIjZjVmNWY1Ii8+PHRleHQgeD0iNTAlIiB5PSI1MCUiIGZvbnQtZmFtaWx5PSJBcmlhbCIgZm9udC1zaXplPSIxNCIgZmlsbD0iIzk5OSIgdGV4dC1hbmNob3I9Im1pZGRsZSIgZHk9Ii4zZW0iPk1vY2sgSW1hZ2U8L3RleHQ+PC9zdmc+'
    return
  }
  
  // 其他错误情况显示错误图片
  img.src = 'data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMjAwIiBoZWlnaHQ9IjIwMCIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj48cmVjdCB3aWR0aD0iMTAwJSIgaGVpZ2h0PSIxMDAlIiBmaWxsPSIjZjVmNWY1Ii8+PHRleHQgeD0iNTAlIiB5PSI1MCUiIGZvbnQtZmFtaWx5PSJBcmlhbCIgZm9udC1zaXplPSIxNCIgZmlsbD0iIzk5OSIgdGV4dC1hbmNob3I9Im1pZGRsZSIgZHk9Ii4zZW0iPkltYWdlIEVycm9yPC90ZXh0Pjwvc3ZnPg=='
}
</script>

<template>
  <div class="generation_contain">
    <div class="generation_head">
      <div class="header_content">
        <div class="header_left">
          <b class="content_title" style="font-size: 23px">Storyboard Image Generation</b>
          <el-popover
            class="box-item custom-popover"
            title=""
            content=""
            placement="bottom-start"
          >
            <template #reference>
              <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="currentColor" class="size-4 icon">
                <path fill-rule="evenodd" d="M15 8A7 7 0 1 1 1 8a7 7 0 0 1 14 0Zm-6 3.5a1 1 0 1 1-2 0 1 1 0 0 1 2 0ZM7.293 5.293a1 1 0 1 1 .99 1.667c-.459.134-1.033.566-1.033 1.29v.25a.75.75 0 1 0 1.5 0v-.115a2.5 2.5 0 1 0-2.518-4.153.75.75 0 1 0 1.061 1.06Z" clip-rule="evenodd"/>
              </svg>
            </template>
          </el-popover>
        </div>
        
        <div class="header_buttons">
          <el-button 
            type="primary" 
            :disabled="!canGenerate || isGenerating"
            :loading="isGenerating"
            @click="generateImages"
            class="generate-button"
            size="default"
          >
            <span class="button-icon" aria-hidden="true">
              <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="currentColor">
                <path fill-rule="evenodd" d="M6.333 4.478A4 4 0 0 0 1 8.25c0 .414.336.75.75.75h3.322c.572.71 1.219 1.356 1.928 1.928v3.322c0 .414.336.75.75.75a4 4 0 0 0 3.772-5.333A10.721 10.721 0 0 0 15 1.75a.75.75 0 0 0-.75-.75c-3.133 0-5.953 1.34-7.917 3.478ZM12 5.5a1.5 1.5 0 1 1-3 0 1.5 1.5 0 0 1 3 0Z" clip-rule="evenodd" />
                <path d="M3.902 10.682a.75.75 0 1 0-1.313-.725 4.764 4.764 0 0 0-.469 3.36.75.75 0 0 0 .564.563 4.76 4.76 0 0 0 3.359-.47.75.75 0 1 0-.725-1.312 3.231 3.231 0 0 1-1.81.393 3.232 3.232 0 0 1 .394-1.81Z" />
              </svg>
            </span>
            {{ isGenerating ? 'Generating...' : 'Generate Images' }}
          </el-button>
          
          <el-button 
            type="success" 
            :disabled="generatedImages.length === 0"
            @click="downloadAllImages"
            class="download-button"
            size="default"
          >
            <span class="button-icon" aria-hidden="true">
              <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="currentColor">
                <path d="M8 1a.75.75 0 0 1 .75.75V5h-1.5V1.75A.75.75 0 0 1 8 1ZM7.25 5v4.44L6.03 8.22a.75.75 0 0 0-1.06 1.06l2.5 2.5a.75.75 0 0 0 1.06 0l2.5-2.5a.75.75 0 1 0-1.06-1.06L8.75 9.44V5H11a2 2 0 0 1 2 2v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2h2.25Z" />
              </svg>
            </span>
            Download Images
          </el-button>
        </div>
      </div>
    </div>
    <div class="generation_page">
      <div class="generation_left">
        <div class="label-row">
          <b class="content_title" style="font-size: 18px">Scene Description:</b>
          <div class="label-actions">
            <el-tag v-if="importedFileName" type="info" effect="plain" class="file-tag">{{ importedFileName }}</el-tag>
          </div>
        </div>
        <div
          class="textarea-wrap"
          :class="{ 'dragging': isDragging }"
          @dragover="onDragOver"
          @dragleave="onDragLeave"
          @drop="onDrop"
        >
          <el-input
            class="form-control"
            v-model="textarea"
            :input-style="{ minHeight: '40vh' }"
            :autosize="{ minRows: 12, maxRows: 24 }"
            type="textarea"
            placeholder="Describe the scene, characters, and actions."
          />
          <input
            ref="fileInputRef"
            type="file"
            accept=".txt,.md,.rtf,.srt,.vtt,text/plain,text/markdown,text/rtf,application/x-subrip,text/vtt"
            class="hidden-file-input"
            @change="onFileInputChange"
          />
          <el-tooltip content="Import script (.txt/.md/.rtf/.srt/.vtt) or drag a file here">
            <el-button
              class="import-btn"
              size="small"
              type="primary"
              plain
              @click="openFilePicker"
            >
              Import Script
            </el-button>
          </el-tooltip>
        </div>

        <b class="content_title" style="font-size: 18px; margin-top: 1vh">Generation Settings:</b>
        <div class="generation_settings">
          <div class="field-row">
            <span class="field-label">Images:</span>
            <el-input-number
              v-model="images"
              :min="1"
              :max="MAX_IMAGES"
              @change="onImagesManualChange"
            />
          </div>
          Style:
          <el-select v-model="styleValue" placeholder="Select" class="fullwidth">
            <el-option
              v-for="item in styleOptions"
              :key="(item as any).value"
              :label="(item as any).label"
              :value="(item as any).value"
            />
          </el-select>

          Layout:
          <el-select v-model="layoutValue" placeholder="Select" class="fullwidth">
            <el-option
              v-for="item in layoutOptions"
              :key="(item as any).value"
              :label="(item as any).label"
              :value="(item as any).value"
            />
          </el-select>

          Shot Type:
          <el-select v-model="shotTypeValue" placeholder="Select" class="fullwidth">
            <el-option
              v-for="item in shotTypeOptions"
              :key="(item as any).value"
              :label="(item as any).label"
              :value="(item as any).value"
            />
          </el-select>

          Camera Angle:
          <el-select v-model="cameraAngleValue" placeholder="Select" class="fullwidth">
            <el-option
              v-for="item in cameraAngleOptions"
              :key="(item as any).value"
              :label="(item as any).label"
              :value="(item as any).value"
            />
          </el-select>

          Image Orientation:
          <el-select v-model="imageOrientation" placeholder="Select" class="fullwidth">
            <el-option
              v-for="item in imageOrientationOptions"
              :key="(item as any).value"
              :label="(item as any).label"
              :value="(item as any).value"
            />
          </el-select>
        </div>
      </div>

      <div class="generation_right">
        <!-- 用户余额显示 -->
        <div class="user-balance">
          <el-tag :type="canGenerate ? 'success' : 'warning'" effect="plain">
            {{ userBalanceText }}
          </el-tag>
        </div>


        <!-- 骨架屏加载状态 -->
        <div class="generation_results" v-if="skeletonLoading">
          <div class="results-header">
            <h3>Generating Images...</h3>
          </div>
          
          <div class="images-grid">
            <div 
              v-for="n in skeletonCount" 
              :key="`skeleton-${n}`" 
              class="image-item"
            >
              <el-skeleton :loading="true" animated>
                <template #template>
                  <el-skeleton-item variant="image" style="width: 100%; height: 200px" />
                  <div style="padding: 14px">
                    <el-skeleton-item variant="h3" style="width: 50%" />
                    <div style="margin-top: 16px">
                      <el-skeleton-item variant="text" style="width: 100%" />
                      <el-skeleton-item variant="text" style="width: 80%" />
                    </div>
                  </div>
                </template>
              </el-skeleton>
            </div>
          </div>
        </div>

        <!-- 生成结果显示区域 -->
        <div class="generation_results" v-else-if="generatedImages.length > 0">
          <div class="results-header">
            <h3>Generated Images ({{ generatedImages.length }})</h3>
            <div class="results-actions">
              <el-button 
                type="danger" 
                plain 
                size="small"
                @click="clearGeneratedImages"
                class="clear-button"
              >
                <span class="qa_icon" aria-hidden="true">
                  <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="currentColor" class="button_icon">
                    <path fill-rule="evenodd" d="M5 3.25a.75.75 0 0 0-1.5 0v2.5a.75.75 0 0 0 1.5 0v-2.5ZM8.75 3a.75.75 0 0 0-1.5 0v2.5a.75.75 0 0 0 1.5 0V3ZM12 3.25a.75.75 0 0 1 1.5 0v2.5a.75.75 0 0 1-1.5 0v-2.5ZM2.5 7.5a.75.75 0 0 1 .75-.75h9.5a.75.75 0 0 1 0 1.5h-9.5a.75.75 0 0 1-.75-.75ZM2.5 10a.75.75 0 0 1 .75-.75h9.5a.75.75 0 0 1 0 1.5h-9.5a.75.75 0 0 1-.75-.75ZM2.5 12.5a.75.75 0 0 1 .75-.75h9.5a.75.75 0 0 1 0 1.5h-9.5a.75.75 0 0 1-.75-.75Z" clip-rule="evenodd" />
                  </svg>
                </span>
                Clear All
              </el-button>
            </div>
          </div>
          
          <div class="images-grid">
            <div 
              v-for="(image, index) in generatedImages" 
              :key="index" 
              class="image-item"
            >
              <div class="image-container" :class="imageOrientation">
                <img 
                  :src="image.image_url" 
                  :alt="`Shot ${image.shot_no}`"
                  @error="handleImageError"
                />
                <div class="image-overlay">
                  <el-button 
                    size="small" 
                    type="primary" 
                    @click="downloadImage(image.image_url, `shot_${image.shot_no}.jpg`)"
                  >
                    Download
                  </el-button>
                </div>
              </div>
              <div class="image-info">
                <div class="shot-number">Shot {{ image.shot_no }}</div>
                <div class="shot-description" v-if="image.shot_data?.description">
                  {{ image.shot_data.description }}
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- 空状态 -->
        <div class="empty-state" v-else>
          <div class="empty-icon">
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor" class="empty-icon-svg">
              <path fill-rule="evenodd" d="M1.5 6a2.25 2.25 0 0 1 2.25-2.25h16.5A2.25 2.25 0 0 1 22.5 6v12a2.25 2.25 0 0 1-2.25 2.25H3.75A2.25 2.25 0 0 1 1.5 18V6ZM3 16.06V18c0 .414.336.75.75.75h16.5A.75.75 0 0 0 21 18v-1.94l-2.69-2.689a1.5 1.5 0 0 0-2.12 0l-2.69 2.689a1.5 1.5 0 0 1-2.12 0L8.81 13.37a1.5 1.5 0 0 0-2.12 0L3 16.06Zm10.125-7.81a1.125 1.125 0 1 1 2.25 0 1.125 1.125 0 0 1-2.25 0Z" clip-rule="evenodd" />
            </svg>
          </div>
          <p>No images generated yet</p>
          <p class="empty-hint">Enter a scene description and click "Generate Storyboard" to create images</p>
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
.button_icon {
  width: 16px;
  height: 16px;
  fill: currentColor;
}

.generation_contain {
  display: flex;
  flex-direction: column;
  gap: 1vh;
}
.generation_head {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 1vh;
}
.generation_page {
  display: flex;
  flex-direction: row;
  background-color: white;
  width: 100%;
  height: 82vh;
  border-radius: 15px;
  padding: 2vh;
  box-sizing: border-box;
  overflow: hidden; /* prevent the inner flex children from visually overflowing */
}
.generation_left {
  display: flex;
  flex-direction: column;
  gap: 1vh;
  flex: 0 0 clamp(340px, 42vh, 520px); /* fixed column basis using vh, with sane limits */
  max-width: 100%;
  height: 100%;          /* fill the parent (80vh minus padding already applied on container) */
  overflow-y: auto;      /* scroll vertically instead of being clipped */
  overflow-x: hidden;    /* avoid horizontal scrollbars */
  padding-right: 0.5vh;  /* avoid scrollbar overlay on content */
  box-sizing: border-box;
}
.form-control :deep(.el-textarea__inner) {
  min-height: 42vh !important;
  font-size: 1.9vh;
  line-height: 2.6vh;
}

.generation_settings {
  display: flex;
  flex-direction: column;
  gap: 1vh;
}

.generation_right {
  flex: 1 1 auto;
  min-height: 76vh;
  border-radius: 1.2vh;
  margin-left: 2vh;
  background: #fafafa;
  min-width: 0;     /* allow flex item to shrink below content width */
  overflow: auto;   /* enable scrolling inside the right panel */
  box-sizing: border-box;
  position: relative;     /* allow absolute-positioned buttons inside */
  padding: 0.5vh;           /* inner padding so buttons don't hug the edge */
}
.content_title { line-height: 3vh; }

.fullwidth { width: 100%; }
.generation_left :deep(.el-select),
.generation_left :deep(.el-input) { width: 100%; }
.generation_left :deep(.el-input__wrapper) { width: 100%; }
.generation_left :deep(.el-select .el-input) { width: 100%; }

.textarea-wrap {
  position: relative;
  width: 100%;
  border-radius: 0.8vh;
  box-sizing: border-box;
}
.hidden-file-input {
  display: none;
}
.import-btn {
  position: absolute;
  right: 1.2vh;
  bottom: 1.2vh;
}

/* 用户余额显示 */
.user-balance {
  margin-bottom: 1vh;
  text-align: center;
}

/* 头部区域布局 */
.generation_head {
  margin-bottom: 2vh;
}

.header_content {
  display: flex;
  justify-content: flex-start;
  align-items: center;
  gap: 2vh;
}

.header_left {
  display: flex;
  align-items: center;
  gap: 1vh;
}

.header_buttons {
  display: flex;
  gap: 1vh;
  align-items: center;
  flex-shrink: 0;
  margin-left: auto;
}

.generate-button {
  background: linear-gradient(135deg, #ff6b9d 0%, #ff8fab 100%);
  border: none;
  color: white;
  font-weight: 600;
  padding: 0.8vh 1.5vh;
  border-radius: 8px;
  box-shadow: 0 2px 8px rgba(255, 107, 157, 0.3);
  transition: all 0.3s ease;
  min-width: 140px;
}

.generate-button:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow: 0 4px 12px rgba(255, 107, 157, 0.4);
  background: linear-gradient(135deg, #ff5a8a 0%, #ff7a9b 100%);
}

.generate-button:disabled {
  opacity: 0.6;
  cursor: not-allowed;
  transform: none;
}

.download-button {
  background: linear-gradient(135deg, #4f46e5 0%, #6366f1 100%);
  border: none;
  color: white;
  font-weight: 600;
  padding: 0.8vh 1.5vh;
  border-radius: 8px;
  box-shadow: 0 2px 8px rgba(79, 70, 229, 0.3);
  transition: all 0.3s ease;
  min-width: 140px;
}

.download-button:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow: 0 4px 12px rgba(79, 70, 229, 0.4);
  background: linear-gradient(135deg, #4338ca 0%, #5b21b6 100%);
}

.download-button:disabled {
  opacity: 0.6;
  cursor: not-allowed;
  transform: none;
}

.button-icon {
  margin-right: 0.5vh;
  width: 1em;
  height: 1em;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

/* 生成结果显示区域 */
.generation_results {
  flex: 1;
  overflow-y: auto;
}

.results-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 1vh;
  padding-bottom: 0.5vh;
  border-bottom: 1px solid #e4e7ed;
}

.results-header h3 {
  margin: 0;
  font-size: 1.2em;
  color: #303133;
}

.results-actions {
  display: flex;
  gap: 1vh;
  align-items: center;
}

.clear-button {
  background-color: #f56c6c !important;
  border-color: #f56c6c !important;
  color: white !important;
}

.clear-button:hover {
  background-color: #f78989 !important;
  border-color: #f78989 !important;
}

/* 离开确认弹窗样式 */
:deep(.leave-confirm-dialog) {
  border-radius: 12px;
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.12);
}

:deep(.leave-confirm-dialog .el-message-box__header) {
  padding: 20px 24px 0;
  border-bottom: none;
}

:deep(.leave-confirm-dialog .el-message-box__title) {
  font-size: 18px;
  font-weight: 600;
  color: #303133;
}

:deep(.leave-confirm-dialog .el-message-box__content) {
  padding: 16px 24px 20px;
}

:deep(.leave-confirm-dialog .el-message-box__btns) {
  padding: 0 24px 20px;
  gap: 12px;
}

:deep(.leave-confirm-dialog .el-button) {
  padding: 10px 20px;
  border-radius: 8px;
  font-weight: 500;
}

:deep(.leave-confirm-dialog .el-button--default) {
  border: 1px solid #dcdfe6;
  background: #fff;
  color: #606266;
}

:deep(.leave-confirm-dialog .el-button--default:hover) {
  border-color: #c0c4cc;
  background: #f5f7fa;
}

:deep(.leave-confirm-dialog .el-button--primary) {
  background: #f56c6c;
  border-color: #f56c6c;
  color: #fff;
}

:deep(.leave-confirm-dialog .el-button--primary:hover) {
  background: #f78989;
  border-color: #f78989;
}

/* 下载确认弹窗样式 */
:deep(.download-confirm-dialog) {
  border-radius: 12px;
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.12);
}

:deep(.download-confirm-dialog .el-message-box__header) {
  padding: 20px 24px 0;
  border-bottom: none;
}

:deep(.download-confirm-dialog .el-message-box__title) {
  font-size: 18px;
  font-weight: 600;
  color: #303133;
}

:deep(.download-confirm-dialog .el-message-box__content) {
  padding: 16px 24px 20px;
}

:deep(.download-confirm-dialog .el-message-box__btns) {
  padding: 0 24px 20px;
  gap: 12px;
}

:deep(.download-confirm-dialog .el-button) {
  padding: 10px 20px;
  border-radius: 8px;
  font-weight: 500;
}

:deep(.download-confirm-dialog .el-button--default) {
  border: 1px solid #dcdfe6;
  background: #fff;
  color: #606266;
}

:deep(.download-confirm-dialog .el-button--default:hover) {
  border-color: #c0c4cc;
  background: #f5f7fa;
}

:deep(.download-confirm-dialog .el-button--primary) {
  background: #409eff;
  border-color: #409eff;
  color: #fff;
}

:deep(.download-confirm-dialog .el-button--primary:hover) {
  background: #66b1ff;
  border-color: #66b1ff;
}

/* 确认弹窗样式 */
:deep(.generation-confirm-dialog) {
  width: 500px;
}

:deep(.generation-confirm-dialog .el-message-box__content) {
  white-space: pre-line;
  font-family: 'Courier New', monospace;
  font-size: 14px;
  line-height: 1.6;
}

/* 图像网格 - 响应式布局 */
.images-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
  gap: 2vh;
  padding: 1vh;
  max-width: 100%;
}

.image-item {
  background: white;
  border-radius: 12px;
  overflow: hidden;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
  transition: all 0.3s ease;
  min-height: 350px;
  display: flex;
  flex-direction: column;
}

.image-item:hover {
  transform: translateY(-4px);
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.15);
}

.image-container {
  position: relative;
  width: 100%;
  height: 25vh; /* 使用vh单位，更合理的响应式高度 */
  overflow: hidden;
  flex-shrink: 0;
}

/* 根据图像方向调整容器高度 */
.image-container.landscape {
  height: 25vh; /* 横图 16:9 比例，使用vh */
}

.image-container.portrait {
  height: 35vh; /* 竖图 3:4 比例，使用vh */
}

.image-container img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  object-position: center;
  transition: transform 0.3s ease;
}

.image-container:hover img {
  transform: scale(1.05);
}

.image-overlay {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  opacity: 0;
  transition: opacity 0.3s ease;
}

.image-container:hover .image-overlay {
  opacity: 1;
}

.image-info {
  padding: 1vh;
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.shot-number {
  font-weight: bold;
  color: #409eff;
  margin-bottom: 0.5vh;
  font-size: 1.1em;
}

.shot-description {
  font-size: 0.9em;
  color: #606266;
  line-height: 1.4;
  display: -webkit-box;
  -webkit-line-clamp: 3;
  line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
  flex: 1;
}

/* 空状态 */
.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 100%;
  color: #909399;
  text-align: center;
}

.empty-icon {
  margin-bottom: 2vh;
}

.empty-icon-svg {
  width: 64px;
  height: 64px;
  opacity: 0.5;
}

.empty-state p {
  margin: 0.5vh 0;
  font-size: 1.1em;
}

.empty-hint {
  font-size: 0.9em !important;
  opacity: 0.7;
}

.textarea-wrap.dragging {
  outline: 2px dashed #9ec5fe;
  outline-offset: 4px;
  background: #f5faff;
}

.textarea-wrap :deep(.el-textarea__inner) {
  transition: background-color .2s ease;
  padding-bottom: 6vh; /* reserve space INSIDE the textarea so the button can sit in the corner */
}
.textarea-wrap.dragging :deep(.el-textarea__inner) {
  background-color: #fbfdff;
}

.label-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1vh;
}
.label-actions {
  display: flex;
  align-items: center;
  gap: 1vh;
}
.file-tag {
  max-width: 28vh;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.field-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1vh;
}
.field-label {
  flex: 0 0 auto;
}
.field-row :deep(.el-input-number) {
  width: 20vh;              /* visible width using vh as requested */
}
.generation_settings :deep(.el-input-number__decrease),
.generation_settings :deep(.el-input-number__increase) {
  height: 4vh;
}
.generation_settings :deep(.el-input__inner) {
  height: 4vh;
  line-height: 4vh;
}

.custom-yellow-button {
  background-color: #ffe17a !important;
  border-color: #ffe17a !important;
  color: #333 !important;
  border-radius: 10px !important;
  margin: 0 !important;
}
.custom-yellow-button:hover {
  background-color: #ffd700 !important;
  border-color: #ffd700 !important;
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
  margin: 0 !important;
}

/* 响应式断点 */
@media (max-width: 768px) {
  .header_content {
    flex-direction: column;
    align-items: stretch;
    gap: 1.5vh;
  }
  
  .header_left {
    justify-content: center;
  }
  
  .header_buttons {
    justify-content: center;
    gap: 1.5vh;
  }
  
  .generate-button,
  .download-button {
    min-width: auto;
    flex: 1;
    max-width: 200px;
  }
  
  .images-grid {
    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: 1vh;
  }
  
  .image-container {
    height: 20vh; /* 平板设备使用较小的vh */
  }
  
  .image-container.landscape {
    height: 20vh;
  }
  
  .image-container.portrait {
    height: 28vh;
  }
  
  .image-item {
    min-height: 250px;
  }
}

@media (max-width: 480px) {
  .header_content {
    gap: 1vh;
  }
  
  .header_buttons {
    flex-direction: column;
    gap: 1vh;
  }
  
  .generate-button,
  .download-button {
    width: 100%;
    padding: 1vh 1.5vh;
    font-size: 14px;
  }
  
  .button-icon {
    margin-right: 0.5vh;
    width: 1em;
    height: 1em;
  }
  
  .images-grid {
    grid-template-columns: 1fr;
    gap: 1vh;
  }
  
  .image-container {
    height: 22vh; /* 手机设备使用适中的vh */
  }
  
  .image-container.landscape {
    height: 22vh;
  }
  
  .image-container.portrait {
    height: 30vh;
  }
  
  .image-item {
    min-height: 280px;
  }
  
  .bottom_buttons {
    flex-direction: column;
    gap: 1vh;
  }
}

.generation_download_button {
  position: absolute;
  right: 2vh;
  bottom: 2vh;
  display: flex;
  gap: 1vh;
  z-index: 5;
}
</style>
