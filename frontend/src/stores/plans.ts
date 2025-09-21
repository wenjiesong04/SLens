import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

export interface Plan {
  id: number
  title: string
  count: number
  date: string
  time: string
  timePeriod: string
  inOrOut: 'Indoor' | 'Outdoors'
  location: string
  lenses: any[]
  checked?: boolean
}

export const usePlansStore = defineStore('plans', () => {
  // 当前选中的plan
  const selectedPlan = ref<Plan | null>(null)
  
  // 保存plan选择到sessionStorage
  const saveSelectedPlan = (plan: Plan) => {
    try {
      sessionStorage.setItem('selected_plan', JSON.stringify(plan))
      selectedPlan.value = plan
    } catch (error) {
      console.error('保存plan选择失败:', error)
    }
  }
  
  // 从sessionStorage恢复plan选择
  const restoreSelectedPlan = (): boolean => {
    try {
      const savedPlan = sessionStorage.getItem('selected_plan')
      console.log('Plans Store: Attempting to restore plan from sessionStorage:', savedPlan)
      if (savedPlan) {
        const plan = JSON.parse(savedPlan)
        console.log('Plans Store: Parsed plan data:', plan)
        selectedPlan.value = plan
        console.log('Plans Store: selectedPlan set to:', selectedPlan.value)
        return true
      }
    } catch (error) {
      console.error('恢复plan选择失败:', error)
      sessionStorage.removeItem('selected_plan')
    }
    console.log('Plans Store: No plan data found in sessionStorage')
    return false
  }
  
  // 清除plan选择
  const clearSelectedPlan = () => {
    selectedPlan.value = null
    sessionStorage.removeItem('selected_plan')
  }
  
  // 更新plan数据
  const updatePlan = (planId: number, updatedPlan: any) => {
    console.log('Plans Store: updatePlan called with planId:', planId, 'updatedPlan:', updatedPlan)
    console.log('Plans Store: Current selectedPlan:', selectedPlan.value)
    
    if (selectedPlan.value && selectedPlan.value.id === planId) {
      const updatedPlanData = {
        id: updatedPlan.id,
        title: updatedPlan.scenes_title,
        count: updatedPlan.lenses_count,
        date: updatedPlan.shooting_date || '',
        time: updatedPlan.shooting_time || '',
        timePeriod: updatedPlan.time_period,
        inOrOut: updatedPlan.interior_or_exterior as 'Indoor' | 'Outdoors',
        location: updatedPlan.shooting_location || '',
        lenses: []
      }
      
      console.log('Plans Store: Updating selectedPlan with new data:', updatedPlanData)
      saveSelectedPlan(updatedPlanData)
      console.log('Plans Store: selectedPlan updated successfully:', selectedPlan.value)
    } else {
      console.log('Plans Store: No matching plan found to update. Current plan ID:', selectedPlan.value?.id, 'Target plan ID:', planId)
    }
  }
  
  // 计算属性：是否有选中的plan
  const hasSelectedPlan = computed(() => !!selectedPlan.value)
  
  // 计算属性：选中的plan名称
  const selectedPlanName = computed(() => selectedPlan.value?.title || '')
  
  return {
    selectedPlan,
    saveSelectedPlan,
    restoreSelectedPlan,
    clearSelectedPlan,
    updatePlan,
    hasSelectedPlan,
    selectedPlanName
  }
})
