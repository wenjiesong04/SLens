import { defineStore } from 'pinia'
import { get } from '@/utils/http'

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

// 获取当前标签页ID
const getCurrentTabId = (): string => {
  let tabId = sessionStorage.getItem('tabId')
  if (!tabId) {
    tabId = `tab_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`
    sessionStorage.setItem('tabId', tabId)
  }
  return tabId
}

export const useProjectsStore = defineStore('projects', {
  state: () => ({
    projects: [] as Project[],
    loading: false,
    currentUserId: null as number | string | null,
    currentTabId: getCurrentTabId(),
  }),
  actions: {
    normalize(p: any, idx = 0): Project {
      return {
        id: p.id ?? p.project_id ?? idx,
        title: p.title ?? p.name ?? 'Untitled',
        type: p.type ?? p.category ?? '',
        template: p.template ?? 'default',
        img: p.img ?? p.cover ?? '',
        fix_date: p.fix_date ?? p.updated_at ?? p.date ?? null,
        date: p.date ?? p.created_at ?? null,
        created_at: p.created_at ?? null,
        updated_at: p.updated_at ?? null,
        script_content: p.script_content ?? null,
      }
    },
    async fetchByUser(userId: number | string) {
      if (!userId) return
      
      // 如果用户ID发生变化，清空当前项目列表
      if (this.currentUserId !== userId) {
        this.projects = []
        this.currentUserId = userId
      }
      
      this.loading = true
      try {
        const res = await get(`/slens/api/users/${userId}/projects`)
        const raw =
          (Array.isArray(res?.data) ? res.data :
          Array.isArray(res?.data?.projects) ? res.data.projects :
          Array.isArray(res?.projects) ? res.projects : [])
        this.projects = (raw || []).map((p: any, i: number) => {
          const normalized = this.normalize(p, i)
          // 调试信息：检查script_content字段
          if (normalized.type === 'Script' && normalized.script_content) {
            console.log('Script项目加载:', {
              id: normalized.id,
              title: normalized.title,
              scriptContent: normalized.script_content,
              hasContent: !!normalized.script_content
            })
          }
          return normalized
        })
      } finally {
        this.loading = false
      }
    },
    addProject(p: Project | any) {
      // 支持后端只返回 id 的情况
      const np = this.normalize(p)
      this.projects.unshift(np)
    },
    updateProject(projectId: number | string, updates: Partial<Project>) {
      const index = this.projects.findIndex(p => p.id == projectId)
      if (index !== -1) {
        this.projects[index] = { ...this.projects[index], ...updates }
      }
    },
    clear() {
      this.projects = []
      this.currentUserId = null
    },
    
    // 检查是否为当前标签页
    isCurrentTab(): boolean {
      const currentTabId = sessionStorage.getItem('tabId')
      return this.currentTabId === currentTabId
    }
  }
})
