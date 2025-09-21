import { ref, computed, onMounted } from 'vue'
import { useProjectsStore } from '@/stores/projects'
import { useUserStore } from '@/stores/user'
import { ElMessage } from 'element-plus'

export interface Project {
  id: number | string
  title: string
  type: string
  template?: string
  img?: string
  date?: string | null
  fix_date?: string | null
  created_at?: string | null
  updated_at?: string | null
  script_content?: string | null
}

export function useProjectSelection(pageKey: string) {
  const projectsStore = useProjectsStore()
  const userStore = useUserStore()
  
  // 当前选中的项目
  const selectedProject = ref<Project | null>(null)
  
  // 项目下拉菜单相关
  const projectDropdownVisible = ref(false)
  
  // 过滤出Storyboard类型的项目
  const storyboardProjects = computed(() => {
    return projectsStore.projects.filter(project => project.type === 'Storyboard')
  })
  
  // 手动选择项目
  const selectProject = (project: Project) => {
    selectedProject.value = project
    projectDropdownVisible.value = false
    ElMessage.success(`Project selected: ${project.title}`)
    
    // 保存项目选择到sessionStorage
    saveSelectedProject(project)
  }
  
  // 保存项目选择到sessionStorage
  const saveSelectedProject = (project: Project) => {
    try {
      const key = `selected_project_${pageKey}`
      sessionStorage.setItem(key, JSON.stringify(project))
    } catch (error) {
      console.error('保存项目选择失败:', error)
    }
  }
  
  // 从sessionStorage恢复项目选择
  const restoreSelectedProject = () => {
    try {
      const key = `selected_project_${pageKey}`
      const savedProject = sessionStorage.getItem(key)
      if (savedProject) {
        const project = JSON.parse(savedProject)
        // 验证项目是否仍然存在于当前项目列表中
        const existsInList = storyboardProjects.value.some(p => p.id === project.id)
        if (existsInList) {
          selectedProject.value = project
          return true
        } else {
          // 如果项目不存在，清除保存的选择
          sessionStorage.removeItem(key)
        }
      }
    } catch (error) {
      console.error('恢复项目选择失败:', error)
      const key = `selected_project_${pageKey}`
      sessionStorage.removeItem(key)
    }
    return false
  }
  
  // 处理项目选择事件（来自其他页面的事件）
  const handleProjectSelect = (event: CustomEvent) => {
    const { project } = event.detail
    console.log(`${pageKey} project selected:`, project)
    
    selectedProject.value = project
    saveSelectedProject(project)
  }
  
  // 初始化项目选择
  const initializeProjectSelection = async () => {
    // 加载用户的项目列表
    const userId = userStore.getCurrentUserId()
    if (userId) {
      await projectsStore.fetchByUser(userId)
      
      // 尝试恢复之前选择的项目
      const restored = restoreSelectedProject()
      if (restored) {
        console.log(`已恢复${pageKey}之前选择的项目:`, selectedProject.value?.title)
      }
    }
  }
  
  // 计算属性：按钮是否应该禁用
  const isNewShotDisabled = computed(() => !selectedProject.value)
  const isExportDisabled = computed(() => !selectedProject.value)
  
  // 导出功能
  const exportData = () => {
    if (!selectedProject.value) {
      ElMessage.warning('Please select a project first')
      return
    }
    
    ElMessage.info('Export feature is under development...')
  }
  
  return {
    selectedProject,
    projectDropdownVisible,
    storyboardProjects,
    selectProject,
    saveSelectedProject,
    restoreSelectedProject,
    handleProjectSelect,
    initializeProjectSelection,
    isNewShotDisabled,
    isExportDisabled,
    exportData
  }
}
