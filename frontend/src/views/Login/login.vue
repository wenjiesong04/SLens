<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import AuthLayout from './components/AuthLayout.vue'
import { post } from '@/utils/http'
import { useProjectsStore } from '@/stores/projects'
import { useUserStore } from '@/stores/user'

type ApiResp<T = any> = { code: number | string; message?: string; data?: T }

// 表单数据
const email = ref('')
const password = ref('')
const router = useRouter()
const projectsStore = useProjectsStore()
const userStore = useUserStore()

// 错误提示
const errors = ref<{ [k: string]: string }>({})
const loading = ref(false)

// 确保页面加载时状态是干净的
const resetForm = () => {
  email.value = ''
  password.value = ''
  errors.value = {}
  loading.value = false
}

// 页面加载时重置表单
onMounted(() => {
  console.log('[Login] Page mounted, resetting form...')
  resetForm()
})

const resetErrors = () => {
  errors.value = {}
}

const isEmail = (val: string) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(val)

const validateFields = () => {
  resetErrors()
  if (!email.value) {
    errors.value.email = 'Email is required'
  } else if (!isEmail(email.value)) {
    errors.value.email = 'Please enter a valid email address'
  }
  if (!password.value) {
    errors.value.password = 'Password is required'
  } else if (password.value.length < 8) {
    errors.value.password = 'Password must be at least 8 characters'
  }
  return Object.keys(errors.value).length === 0
}

const onSubmit = async (e: Event) => {
  e.preventDefault()
  console.log('[Login] Form submitted, validating fields...')
  
  // 检查是否已经有用户登录（当前标签页）
  const currentTabId = sessionStorage.getItem('tabId')
  if (currentTabId) {
    const userKey = `user_${currentTabId}`
    const existingUser = localStorage.getItem(userKey)
    if (existingUser) {
      console.log('[Login] User already logged in, redirecting to home...')
      router.push('/home')
      return
    }
  }
  
  if (!validateFields()) {
    console.log('[Login] Field validation failed')
    return
  }

  loading.value = true
  console.log('[Login] Starting login request...')
  try {
    console.log('[Login] Attempting login with:', { email: email.value })
    const res = await post<ApiResp<{ id: number; user_id: number; username: string; email: string; balance_count: number; permissions: number }>>('/slens/user/login', {
      email: email.value,
      password: password.value
    })

    console.log('[Login] Login response:', res)
    const ok = res && (res.code === 200 || res.code === '200')
    if (ok) {
      console.log('[Login] Login successful, saving user data:', res.data)
      // 登录成功，使用用户 Store 基于标签页保存，避免全局覆盖
      try {
        userStore.saveUser(res.data!)
        
        // 等待用户数据保存完成后再跳转
        await new Promise(resolve => setTimeout(resolve, 100))
        
        console.log('[Login] User data saved, redirecting to home page...')
        router.push('/home')
      } catch (e) {
        console.error('[Login] Failed to save user data:', e)
        // 回退：确保 tabId 存在
        const currentTabId = sessionStorage.getItem('tabId') || `tab_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`
        sessionStorage.setItem('tabId', currentTabId)
        localStorage.setItem(`user_${currentTabId}`, JSON.stringify(res.data))
        
        // 等待数据保存完成
        await new Promise(resolve => setTimeout(resolve, 100))
        
        console.log('[Login] Fallback save completed, redirecting to home page...')
        router.push('/home')
      }
    } else {
      console.log('[Login] Login failed:', res?.message)
      errors.value.password = res?.message || 'Login failed'
    }
  } catch (error) {
    console.error('[Login] Login error:', error)
    errors.value.password = 'Password failed'
  } finally {
    loading.value = false
    console.log('[Login] Login process completed')
  }
}
</script>

<template>
  <AuthLayout>
    <div class="grid-content ep-bg-purple" id="login_box">
      <div class="login_part">
        <div class="login_icon">
          <img id="icon_img" src="@/assets/images/SLens_icon.jpg" alt="icon"/>
          <span class="title">Welcome to SLens</span>
        </div>
        <hr>
        <form class="login_form" method="POST" @submit="onSubmit">
          <label class="tip">Account:
            <span v-if="errors.email" style="color:#e74c3c;font-size:12px">{{ errors.email }}</span>
          </label>
          <label><input v-model="email" type="email" name="email" placeholder="Email address"></label>
          <label class="tip">Password:
            <span v-if="errors.password" style="color:#e74c3c;font-size:12px">{{ errors.password }}</span>
          </label>
          <label><input v-model="password" type="password" name="password" style="margin-bottom: 20px" placeholder="Password"></label>
          <br><br>
          <button type="submit" class="login_btn btn" :disabled="loading" @click="console.log('Button clicked!')">
            {{ loading ? 'Signing In...' : 'Sign In' }}
          </button>
          <button type="reset" class="reset_btn btn mb-5">Reset</button>
          <div class="ls_prompt">
            Don't have an account yet?
            <router-link to="/register" class="signup_link">Sign Up!</router-link>
          </div>
        </form>
      </div>
    </div>
  </AuthLayout>
</template>

<style scoped>
.grid-content {
  height: 100%;
}

#login_box {
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
}

.login_part {
  border-radius: 20px;
  display: flex;
  flex-direction: column;
  align-items: center;
  background-color: white;
  margin: 10vh 7vh;
  padding: 3vh 3vh;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.15);
  max-height: 100vh;
  overflow: hidden;
}

.login_icon {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-around;
}

#icon_img {
  width: 10vh;
  height: 10vh;
  border-radius: 15px;
  align-self: center;
}

.title {
  font-size: 2.0vw;
  font-weight: bold;
  font-family: 'Segoe UI', 'Arial Rounded MT Bold', 'Helvetica', sans-serif;
  background: linear-gradient(90deg, #f59fc2, #ffe17a);
  -webkit-background-clip: text;
  background-clip: text;
  -webkit-text-fill-color: transparent;
  text-shadow: 2px 2px 4px rgba(0, 0, 0, 0.2);
  margin-left: 2vh;
}

hr {
  width: 95%;
  border: none;
  border-top: 1px solid #f59fc2;
  margin: 2vh 0;
  border-radius: 1px;
}

.login_form {
  display: flex;
  flex-direction: column;
  width: 100%;
  max-width: 300px;
  gap: 12px;
  padding: 10px 0;
}

.login_form input {
  width: 90%;
  padding: 10px 12px;
  border: 1px solid #ccc;
  border-radius: 8px;
  font-size: 0.95rem;
  outline: none;
  transition: border-color 0.3s ease;
}

.login_form input:focus {
  border-color: #f59fc2;
}

.login_btn,
.reset_btn {
  width: 100%;
  padding: 10px 0;
  border: none;
  border-radius: 8px;
  font-weight: bold;
  font-size: 1rem;
  background-color: #f59fc2;
  color: white;
  transition: background-color 0.3s ease;
  cursor: pointer;
}

.reset_btn {
  background-color: #ffe17a;
  color: #333;
  cursor: pointer;
}

.login_btn:hover:not(:disabled) {
  background-color: #ec4e91;
}

.login_btn:disabled {
  background-color: #ccc;
  cursor: not-allowed;
}

.reset_btn:hover {
  background-color: #ffd84f;
}

.ls_prompt {
  font-size: 0.9rem;
  margin-top: 12px;
  text-align: center;
}

.tip {
  font-size: 1vw;
  font-family: 'Segoe UI', 'Arial Rounded MT Bold', 'Helvetica', sans-serif;
}

.tip span {
  font-size: 0.5vw;
  font-family: "Academy Engraved LET";
}

.signup_link {
  color: #f59fc2;
  text-decoration: none;
  font-weight: bold;
  margin-left: 5px;
}

.signup_link:hover {
  color: #ffe17a;
}
</style>
