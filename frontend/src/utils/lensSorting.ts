/**
 * 镜头排序和镜号管理工具
 * 支持拖拽排序、添加删除操作后的镜号重新计算
 */

export interface LensItem {
  id: number
  order_index: number
  lens_no: string
  [key: string]: any
}

/**
 * 解析镜号，支持数字和字母后缀格式
 * @param lensNo 镜号字符串，如 "1", "1A", "2B", "10"
 * @returns 解析结果 {number: 数字部分, suffix: 字母后缀}
 */
export function parseLensNo(lensNo: string): { number: number; suffix: string } {
  const match = lensNo.match(/^(\d+)([A-Za-z]*)$/)
  if (!match) {
    return { number: 1, suffix: '' }
  }
  
  return {
    number: parseInt(match[1], 10),
    suffix: match[2] || ''
  }
}

/**
 * 生成镜号字符串
 * @param number 数字部分
 * @param suffix 字母后缀
 * @returns 镜号字符串
 */
export function formatLensNo(number: number, suffix: string = ''): string {
  return `${number}${suffix}`
}

/**
 * 智能镜号排序算法
 * 根据拖拽后的新顺序重新计算镜号，保持逻辑连续性
 * @param lenses 镜头列表（按新顺序排列）
 * @returns 更新后的镜头列表
 */
export function recalculateLensNumbers(lenses: LensItem[]): LensItem[] {
  if (lenses.length === 0) return lenses
  
  // 创建副本避免修改原数组
  const updatedLenses = lenses.map(lens => ({ ...lens }))
  
  // 按当前顺序重新分配镜号
  updatedLenses.forEach((lens, index) => {
    lens.order_index = index + 1
    lens.lens_no = (index + 1).toString()
  })
  
  return updatedLenses
}

/**
 * 在指定位置插入新镜头
 * @param lenses 当前镜头列表
 * @param newLens 新镜头
 * @param insertIndex 插入位置
 * @returns 更新后的镜头列表
 */
export function insertLensAt(lenses: LensItem[], newLens: LensItem, insertIndex: number): LensItem[] {
  const updatedLenses = [...lenses]
  
  // 插入新镜头
  updatedLenses.splice(insertIndex, 0, newLens)
  
  // 重新计算所有镜头的排序和镜号
  return recalculateLensNumbers(updatedLenses)
}

/**
 * 删除指定镜头
 * @param lenses 当前镜头列表
 * @param lensId 要删除的镜头ID
 * @returns 更新后的镜头列表
 */
export function removeLensById(lenses: LensItem[], lensId: number): LensItem[] {
  const updatedLenses = lenses.filter(lens => lens.id !== lensId)
  
  // 重新计算剩余镜头的排序和镜号
  return recalculateLensNumbers(updatedLenses)
}

/**
 * 拖拽排序后重新计算镜号
 * @param lenses 当前镜头列表
 * @param draggedIndex 拖拽的源位置
 * @param targetIndex 目标位置
 * @returns 更新后的镜头列表
 */
export function reorderLenses(lenses: LensItem[], draggedIndex: number, targetIndex: number): LensItem[] {
  if (draggedIndex === targetIndex) return lenses
  
  const updatedLenses = [...lenses]
  const draggedLens = updatedLenses[draggedIndex]
  
  // 移除拖拽的镜头
  updatedLenses.splice(draggedIndex, 1)
  
  // 在目标位置插入
  updatedLenses.splice(targetIndex, 0, draggedLens)
  
  // 重新计算所有镜头的排序和镜号
  return recalculateLensNumbers(updatedLenses)
}

/**
 * 生成新镜头的默认镜号
 * @param existingLenses 现有镜头列表
 * @returns 新的镜号
 */
export function generateNewLensNo(existingLenses: LensItem[]): string {
  if (existingLenses.length === 0) {
    return '1'
  }
  
  // 找到最大的镜号数字
  const maxNumber = Math.max(...existingLenses.map(lens => {
    const parsed = parseLensNo(lens.lens_no)
    return parsed.number
  }))
  
  return (maxNumber + 1).toString()
}

/**
 * 验证镜号格式是否正确
 * @param lensNo 镜号字符串
 * @returns 是否有效
 */
export function isValidLensNo(lensNo: string): boolean {
  return /^\d+[A-Za-z]*$/.test(lensNo)
}

/**
 * 比较两个镜号的大小（用于排序）
 * @param a 镜号A
 * @param b 镜号B
 * @returns 比较结果
 */
export function compareLensNo(a: string, b: string): number {
  const parsedA = parseLensNo(a)
  const parsedB = parseLensNo(b)
  
  // 先比较数字部分
  if (parsedA.number !== parsedB.number) {
    return parsedA.number - parsedB.number
  }
  
  // 数字部分相同，比较字母后缀
  return parsedA.suffix.localeCompare(parsedB.suffix)
}

/**
 * 按镜号排序镜头列表
 * @param lenses 镜头列表
 * @returns 排序后的镜头列表
 */
export function sortLensesByLensNo(lenses: LensItem[]): LensItem[] {
  return [...lenses].sort((a, b) => compareLensNo(a.lens_no, b.lens_no))
}
