// axios 基础封装
import axios from 'axios'
import type { AxiosRequestConfig } from 'axios'
import { useUserStore } from '@/stores/user'

const httpInstance = axios.create({
  // 使用相对路径，配合Vite代理
  baseURL: '',
  timeout: 300000, // 增加到300秒（5分钟），适合高质量AI图像生成
  withCredentials: true,
  headers: {
    'Content-Type': 'application/json',
  }
})
// 拦截器

// axios请求拦截器
httpInstance.interceptors.request.use(config => {
  // 添加用户ID头 - 仅在已登录状态下添加
  try {
    const userStore = useUserStore()
    const userId = userStore.getCurrentUserId()
    console.log('HTTP Interceptor - User Store:', userStore)
    console.log('HTTP Interceptor - User ID:', userId)
    console.log('HTTP Interceptor - User Value:', userStore.user)
    
    // 只有在用户已登录且user_id有效时才添加请求头
    if (userId && userId !== null && userId !== undefined) {
      config.headers['X-User-Id'] = userId.toString()
      console.log('HTTP Request with User ID:', userId, 'URL:', config.url)
    } else {
      // 对于注册/登录等不需要user_id的请求，静默处理
      console.log('HTTP Request without User ID (normal for auth endpoints):', config.url)
    }
  } catch (error) {
    console.error('Error in HTTP interceptor:', error)
  }
  return config
}, e => Promise.reject(e))

// axios响应拦截器
httpInstance.interceptors.response.use(res => {
  // 在成功响应时，针对关键资源的创建操作广播全局事件，便于首页统计刷新
  try {
    if (typeof window !== 'undefined') {
      const method = String(res?.config?.method || 'get').toLowerCase()
      const url = String(res?.config?.url || '')
      // 仅对创建类操作进行广播；项目与模板在各自视图已手动广播，此处重点覆盖拍摄计划与镜头
      if (method === 'post') {
        let entity: string | null = null
        if (url.startsWith('/slens/api/shooting_plans')) entity = 'shooting_plan'
        else if (url.startsWith('/slens/api/shots')) entity = 'shot'
        if (entity) {
          const id = (res?.data?.data?.id ?? res?.data?.id)
          window.dispatchEvent(new CustomEvent('slens:data:changed', {
            detail: { entity, action: 'create', id }
          }))
        }
      }
    }
  } catch (err) {
    // 静默忽略广播过程中的异常，避免影响主流程
  }
  return res.data
}, e => {
  return Promise.reject(e)
})

export default httpInstance

// 提供带泛型的便捷方法，返回的就是已被拦截器处理后的 data
export const get = async <T = any>(url: string, config?: AxiosRequestConfig) => {
  return httpInstance.get<any, T>(url, config)
}

export const post = async <T = any>(url: string, data?: any, config?: AxiosRequestConfig) => {
  return httpInstance.post<any, T>(url, data, config)
}

export const put = async <T = any>(url: string, data?: any, config?: AxiosRequestConfig) => {
  return httpInstance.put<any, T>(url, data, config)
}

export const del = async <T = any>(url: string, config?: AxiosRequestConfig) => {
  return httpInstance.delete<any, T>(url, config)
}

export const patch = async <T = any>(url: string, data?: any, config?: AxiosRequestConfig) => {
  return httpInstance.patch<any, T>(url, data, config)
}

// 专用于文件上传的 POST（multipart/form-data）
export const postForm = async <T = any>(url: string, formData: FormData, config?: AxiosRequestConfig) => {
  return httpInstance.post<any, T>(url, formData, {
    ...(config || {}),
    headers: {
      ...(config?.headers || {}),
      'Content-Type': 'multipart/form-data'
    }
  })
}
