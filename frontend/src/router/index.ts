import {createRouter, createWebHistory} from 'vue-router';

import Login from "@/views/Login/login.vue";
import Register from "@/views/Login/register.vue";

import Layout from "@/views/Layout/index.vue";
import PageContent from "@/views/Home/page_content.vue";
import MainContent from "@/views/Home/main_content.vue";
import Trash_Box from "@/views/Trash/trash_box.vue";

import Project_PageContent from '@/views/Project/page_content.vue';
import Project_MainContent from '@/views/Project/main_content.vue'
import Shooting_Plan from '@/views/Project/main_content_children/shooting_plan.vue'
import Screen_Generation from '@/views/Project/main_content_children/screen_generation.vue'
import Storyboard_Production from '@/views/Project/main_content_children/storyboard_production.vue'
import Storyboard_Preview from '@/views/Project/main_content_children/storyboard_preview.vue'

import Template_PageContent from "@/views/Template/page_content.vue";
import Template_MainContent from "@/views/Template/main_content.vue";

import Script_PageContent from "@/views/Script/page_content.vue";
import Script_MainContent from "@/views/Script/main_content.vue";

import Export_PageContent from "@/views/Export/page_content.vue";
import Export_MainContent from "@/views/Export/main_content.vue";

import Transaction_Journal from "@/views/Notice/transaction_journal.vue"


const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/',
      component: Login,
      meta: {title: 'SLens | Login'}
    },
    {
      path: '/login',
      component: Login,
      meta: {title: 'SLens | Login'}
    },
    {
      path: '/register',
      component: Register,
      meta: {title: 'SLens | Register'}
    },
    {
      path: '/home',
      component: Layout,
      children: [
        {
          path: '',
          name: 'home',
          meta: {title: 'SLens | Home'},
          components: {
            page_content: PageContent,
            main_content: MainContent,
          },
        },
      ]
    },
    {
      path: '/project',
      component: Layout,
      children: [
        {
          path: '',
          name: 'project',
          meta: {title: 'SLens | Project'},
          components: {
            page_content: Project_PageContent,
            main_content: Project_MainContent,
          },
          children: [
            {
              path: '',
              name: 'project_children',
              meta: {title: 'SLens | Project'},
              components: {
                shooting_plan: Shooting_Plan,
                screen_generation: Screen_Generation,
                storyboard_production: Storyboard_Production,
                storyboard_preview: Storyboard_Preview,
              },
            },
          ]
        },
      ]
    },
    {
      path: '/template',
      component: Layout,
      children: [
        {
          path: '',
          name: 'template',
          meta: {title: 'SLens | Template'},
          components: {
            page_content: Template_PageContent,
            main_content: Template_MainContent,
          },
        },
      ]
    },
    {
      path: '/script',
      component: Layout,
      children: [
        {
          path: '',
          name: 'script',
          meta: {title: 'SLens | Script'},
          components: {
            page_content: Script_PageContent,
            main_content: Script_MainContent,
          },
        },
      ]
    },
    {
      path: '/trash',
      component: Layout,
      children: [
        {
          path: '',
          name: 'trash',
          meta: {title: 'SLens | Trash Box'},
          components: {
            page_content: PageContent,
            main_content: Trash_Box,
          },
        },
      ]
    },
    {
      path: '/export',
      component: Layout,
      children: [
        {
          path: '',
          name: 'export',
          meta: {title: 'SLens | Export'},
          components: {
            page_content: Export_PageContent,
            main_content: Export_MainContent,
          },
        },
      ]
    },
    {
      path: '/notice',
      component: Layout,
      children: [
        {
          path: '',
          name: 'notice',
          meta: {title: 'SLens | Notice'},
          components: {
            page_content: PageContent,
            main_content: Transaction_Journal,
          },
        },
      ]
    },
  ]
});

// 获取当前标签页ID（与userStore保持一致）
const getCurrentTabId = (): string => {
  let tabId = sessionStorage.getItem('tabId')
  if (!tabId) {
    tabId = `tab_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`
    sessionStorage.setItem('tabId', tabId)
  }
  return tabId
}

router.beforeEach((to, from, next) => {
  const currentTabId = getCurrentTabId()
  
  // 首先检查当前标签页的用户数据
  const userKey = `user_${currentTabId}`
  let userStr = localStorage.getItem(userKey)
  
  // 如果没有当前标签页的数据，检查是否有其他标签页的用户数据
  if (!userStr) {
    let latestUser = null
    let latestTime = 0
    
    for (let i = 0; i < localStorage.length; i++) {
      const key = localStorage.key(i)
      if (key && key.startsWith('user_tab_')) {
        try {
          const userData = JSON.parse(localStorage.getItem(key) || '{}')
          if (userData.id || userData.user_id) {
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
      localStorage.setItem(userKey, JSON.stringify(latestUser))
      userStr = JSON.stringify(latestUser)
    }
  }
  
  const isLoginPage = to.path === '/login' || to.path === '/register' || to.path === '/'

  console.log('[Router] Checking auth:', {
    path: to.path,
    from: from.path,
    tabId: currentTabId,
    userKey,
    hasUser: !!userStr,
    isLoginPage,
    userData: userStr ? JSON.parse(userStr) : null
  })

  if (!userStr && !isLoginPage) {
    console.log('[Router] No user found, redirecting to login')
    next('/login')
  } else if (userStr && isLoginPage) {
    // 如果用户已登录但访问登录页面，重定向到首页
    console.log('[Router] User already logged in, redirecting to home')
    next('/home')
  } else {
    console.log('[Router] Auth check passed')
    next()
  }
})

export default router
