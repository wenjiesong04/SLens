import { ref, computed } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'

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

export function usePlanSelection() {
  const router = useRouter()
  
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
      if (savedPlan) {
        const plan = JSON.parse(savedPlan)
        selectedPlan.value = plan
        return true
      }
    } catch (error) {
      console.error('恢复plan选择失败:', error)
      sessionStorage.removeItem('selected_plan')
    }
    return false
  }
  
  // 清除plan选择
  const clearSelectedPlan = () => {
    selectedPlan.value = null
    sessionStorage.removeItem('selected_plan')
  }
  
  // 跳转到Storyboard Production页面
  const goToStoryboardProduction = (plan: Plan) => {
    saveSelectedPlan(plan)
    router.push({
      path: '/project',
      query: {
        tab: 'board',
        planId: plan.id.toString()
      }
    })
  }
  
  // 跳转到Storyboard Preview页面
  const goToStoryboardPreview = (plan: Plan) => {
    saveSelectedPlan(plan)
    router.push({
      path: '/project',
      query: {
        tab: 'preview',
        planId: plan.id.toString()
      }
    })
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
    goToStoryboardProduction,
    goToStoryboardPreview,
    hasSelectedPlan,
    selectedPlanName
  }
}
