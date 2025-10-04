/**
 * 时间格式化工具
 * 使用浏览器本地时间显示
 */

export interface TimeFormatOptions {
  includeYear?: boolean
  includeTime?: boolean
  includeSeconds?: boolean
}

/**
 * 格式化时间显示
 * @param timeStr ISO时间字符串或时间戳
 * @param options 格式化选项
 * @returns 格式化后的时间字符串
 */
export const formatTime = (
  timeStr: string | number | Date | null | undefined,
  options: TimeFormatOptions = {}
): string => {
  if (!timeStr) return ''
  
  try {
    const date = new Date(timeStr)
    if (isNaN(date.getTime())) return String(timeStr)
    
    const {
      includeYear = false,
      includeTime = true,
      includeSeconds = false
    } = options
    
    const formatOptions: Intl.DateTimeFormatOptions = {
      month: '2-digit',
      day: '2-digit'
    }
    
    if (includeYear) {
      formatOptions.year = 'numeric'
    }
    
    if (includeTime) {
      formatOptions.hour = '2-digit'
      formatOptions.minute = '2-digit'
      
      if (includeSeconds) {
        formatOptions.second = '2-digit'
      }
    }
    
    // 使用浏览器默认时区和语言设置
    return date.toLocaleString(undefined, formatOptions)
  } catch (error) {
    console.error('Time formatting error:', error)
    return String(timeStr)
  }
}

/**
 * 格式化日期（不包含时间）
 * @param timeStr ISO时间字符串或时间戳
 * @param options 格式化选项
 * @returns 格式化后的日期字符串
 */
export const formatDate = (
  timeStr: string | number | Date | null | undefined,
  options: Omit<TimeFormatOptions, 'includeTime'> = {}
): string => {
  return formatTime(timeStr, { ...options, includeTime: false })
}

/**
 * 格式化日期时间（包含年月日时分）
 * @param timeStr ISO时间字符串或时间戳
 * @param options 格式化选项
 * @returns 格式化后的日期时间字符串
 */
export const formatDateTime = (
  timeStr: string | number | Date | null | undefined,
  options: TimeFormatOptions = {}
): string => {
  return formatTime(timeStr, { ...options, includeYear: true, includeTime: true })
}

/**
 * 格式化简短时间（月日时分）
 * @param timeStr ISO时间字符串或时间戳
 * @param options 格式化选项
 * @returns 格式化后的简短时间字符串
 */
export const formatShortTime = (
  timeStr: string | number | Date | null | undefined,
  options: TimeFormatOptions = {}
): string => {
  return formatTime(timeStr, { ...options, includeYear: false, includeTime: true })
}

/**
 * 获取当前时间的ISO字符串
 * @returns 当前时间的ISO字符串
 */
export const getCurrentISOString = (): string => {
  return new Date().toISOString()
}

/**
 * 获取当前时间戳
 * @returns 当前时间戳
 */
export const getCurrentTimestamp = (): number => {
  return Date.now()
}

/**
 * 检查时间是否有效
 * @param timeStr 时间字符串
 * @returns 是否有效
 */
export const isValidTime = (timeStr: string | number | Date | null | undefined): boolean => {
  if (!timeStr) return false
  
  try {
    const date = new Date(timeStr)
    return !isNaN(date.getTime())
  } catch {
    return false
  }
}
