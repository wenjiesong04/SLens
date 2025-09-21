import { defineStore } from 'pinia'
import { ref, watch } from 'vue'

export interface User {
  id?: number
  user_id?: number
  username?: string
  email?: string
  balance_count?: number
  permissions?: number
}

// 生成唯一的标签页ID
const generateTabId = (): string => {
  return `tab_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`
}

// 获取当前标签页ID
const getCurrentTabId = (): string => {
  let tabId = sessionStorage.getItem('tabId')
  if (!tabId) {
    tabId = generateTabId()
    sessionStorage.setItem('tabId', tabId)
  }
  return tabId
}

export const useUserStore = defineStore('user', () => {
  const user = ref<User | null>(null)
  const isLoggedIn = ref(false)
  const currentTabId = ref<string>(getCurrentTabId())

  // 从localStorage加载用户信息（基于标签页ID，但支持跨标签页共享）
  const loadUser = () => {
    try {
      // 首先尝试从当前标签页的用户数据加载
      const userKey = `user_${currentTabId.value}`
      const userStr = localStorage.getItem(userKey)
      if (userStr) {
        const userData = JSON.parse(userStr)
        user.value = userData
        isLoggedIn.value = true
        console.log('[UserStore] Loaded user from current tab:', userData)
        return userData
      }
      
      // 如果没有当前标签页的数据，检查是否有其他标签页的用户数据
      // 遍历localStorage查找最新的用户数据
      let latestUser = null
      let latestTime = 0
      
      for (let i = 0; i < localStorage.length; i++) {
        const key = localStorage.key(i)
        if (key && key.startsWith('user_tab_')) {
          try {
            const userData = JSON.parse(localStorage.getItem(key) || '{}')
            if (userData.id || userData.user_id) {
              // 检查是否有登录时间戳
              const loginTime = userData.loginTime ? new Date(userData.loginTime).getTime() : 0
              if (loginTime > latestTime) {
                latestTime = loginTime
                latestUser = userData
              }
            }
          } catch (e) {
            // 忽略解析错误
          }
        }
      }
      
      if (latestUser) {
        // 将找到的用户数据复制到当前标签页
        const userData = { ...latestUser }
        localStorage.setItem(userKey, JSON.stringify(userData))
        user.value = userData
        isLoggedIn.value = true
        console.log('[UserStore] Loaded user from other tab:', userData)
        return userData
      }
    } catch (error) {
      console.error('Failed to load user from localStorage:', error)
    }
    return null
  }

  // 保存用户信息到localStorage（基于标签页ID，但支持跨标签页共享）
  const saveUser = (userData: User) => {
    try {
      // 添加登录时间戳
      const userDataWithTime = {
        ...userData,
        loginTime: new Date().toISOString()
      }
      
      // 保存到当前标签页
      const userKey = `user_${currentTabId.value}`
      localStorage.setItem(userKey, JSON.stringify(userDataWithTime))
      
      user.value = userDataWithTime
      isLoggedIn.value = true
      
      // 同时保存到全局用户列表
      updateGlobalUserList(userDataWithTime)
      
      console.log('[UserStore] User saved successfully:', { userKey, userId: userData.id || userData.user_id })
    } catch (error) {
      console.error('Failed to save user to localStorage:', error)
      throw error // 重新抛出错误，让调用者知道保存失败
    }
  }

  // 更新全局用户列表
  const updateGlobalUserList = (userData: User) => {
    try {
      const globalUsersKey = 'global_users'
      const existingUsers = JSON.parse(localStorage.getItem(globalUsersKey) || '[]')
      
      // 检查用户是否已存在
      const userExists = existingUsers.some((u: any) => 
        (u.id === userData.id || u.user_id === userData.user_id) && u.tabId === currentTabId.value
      )
      
      if (!userExists) {
        existingUsers.push({
          ...userData,
          tabId: currentTabId.value,
          loginTime: new Date().toISOString()
        })
        localStorage.setItem(globalUsersKey, JSON.stringify(existingUsers))
      }
    } catch (error) {
      console.error('Failed to update global user list:', error)
    }
  }

  // 获取所有已登录的用户
  const getAllLoggedInUsers = (): Array<User & { tabId: string, loginTime: string }> => {
    try {
      const globalUsersKey = 'global_users'
      return JSON.parse(localStorage.getItem(globalUsersKey) || '[]')
    } catch (error) {
      console.error('Failed to get all logged in users:', error)
      return []
    }
  }

  // 清除用户信息
  const clearUser = () => {
    try {
      console.log('[UserStore] Clearing user data...')
      
      // 清除当前标签页的用户数据
      const userKey = `user_${currentTabId.value}`
      localStorage.removeItem(userKey)
      
      user.value = null
      isLoggedIn.value = false
      
      // 从全局用户列表中移除
      removeFromGlobalUserList()
      
      console.log('[UserStore] User data cleared successfully')
    } catch (error) {
      console.error('Failed to clear user:', error)
    }
  }

  // 从全局用户列表中移除当前用户
  const removeFromGlobalUserList = () => {
    try {
      const globalUsersKey = 'global_users'
      const existingUsers = JSON.parse(localStorage.getItem(globalUsersKey) || '[]')
      const filteredUsers = existingUsers.filter((u: any) => u.tabId !== currentTabId.value)
      localStorage.setItem(globalUsersKey, JSON.stringify(filteredUsers))
    } catch (error) {
      console.error('Failed to remove user from global list:', error)
    }
  }

  // 获取当前用户ID
  const getCurrentUserId = (): number | null => {
    return user.value?.id || user.value?.user_id || null
  }

  // 检查用户是否发生变化
  const hasUserChanged = (newUser: User): boolean => {
    if (!user.value) return true
    const currentId = user.value.id || user.value.user_id
    const newId = newUser.id || newUser.user_id
    return currentId !== newId
  }

  // 监听localStorage变化
  const setupStorageListener = () => {
    const handleStorageChange = (e: StorageEvent) => {
      // 监听当前标签页的用户数据变化
      if (e.key === `user_${currentTabId.value}`) {
        if (e.newValue) {
          try {
            const newUser = JSON.parse(e.newValue)
            if (hasUserChanged(newUser)) {
              console.log('[UserStore] User changed, updating state...')
              user.value = newUser
              isLoggedIn.value = true
              // 触发用户变化事件
              window.dispatchEvent(new CustomEvent('userChanged', { detail: newUser }))
            }
          } catch (error) {
            console.error('Failed to parse user data from storage event:', error)
          }
        } else {
          // user被删除
          user.value = null
          isLoggedIn.value = false
          window.dispatchEvent(new CustomEvent('userLoggedOut'))
        }
      }
    }

    window.addEventListener('storage', handleStorageChange)
    
    // 返回清理函数
    return () => {
      window.removeEventListener('storage', handleStorageChange)
    }
  }

  // 页面卸载时清理
  const cleanup = () => {
    removeFromGlobalUserList()
  }

  // 监听页面卸载
  if (typeof window !== 'undefined') {
    window.addEventListener('beforeunload', cleanup)
  }

  return {
    user,
    isLoggedIn,
    currentTabId,
    loadUser,
    saveUser,
    clearUser,
    getCurrentUserId,
    hasUserChanged,
    getAllLoggedInUsers,
    setupStorageListener,
    cleanup
  }
})
