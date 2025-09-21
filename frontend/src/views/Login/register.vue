<script setup lang="ts">
import {ref} from 'vue'
import { useRouter } from 'vue-router'
import AuthLayout from './components/AuthLayout.vue'
import { get, post } from '@/utils/http'
type ApiResp<T = any> = { code: number | string; message?: string; data?: T }

// 表单数据
const email = ref('')
const username = ref('')
const captcha = ref('')
const password = ref('')
const passwordConfirm = ref('')
const router = useRouter()

// 发送验证码按钮状态
const sending = ref(false)
const countdown = ref(0)
let timer: number | undefined

// 错误提示
const errors = ref<{ [k: string]: string }>({})

const resetErrors = () => {
  errors.value = {}
}

const isEmail = (val: string) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(val)

const validateFields = () => {
  resetErrors()
  if (!email.value) {
    errors.value.email = 'E-mail is required'
  } else if (!isEmail(email.value)) {
    errors.value.email = 'Please enter a valid email address'
  }
  if (!captcha.value) {
    errors.value.captcha = 'Captcha is required'
  } else if (captcha.value.length !== 6) {
    errors.value.captcha = 'Captcha must be 6 characters'
  }
  if (!username.value) {
    errors.value.username = 'Username is required'
  } else if (username.value.length < 2 || username.value.length > 20) {
    errors.value.username = 'Username length 2~20'
  }
  if (!password.value) {
    errors.value.password = 'Password is required'
  } else if (password.value.length < 8 || password.value.length > 20) {
    errors.value.password = 'Password length 8~20'
  }
  if (!passwordConfirm.value) {
    errors.value.passwordConfirm = 'Please confirm password'
  } else if (password.value && passwordConfirm.value !== password.value) {
    errors.value.passwordConfirm = 'Passwords do not match'
  }
  return Object.keys(errors.value).length === 0
}

const startCountdown = (seconds: number) => {
  countdown.value = seconds
  sending.value = true
  timer && window.clearInterval(timer)
  timer = window.setInterval(() => {
    if (countdown.value <= 1) {
      window.clearInterval(timer)
      timer = undefined
      sending.value = false
      countdown.value = 0
    } else {
      countdown.value -= 1
    }
  }, 1000)
}

// 发送验证码（成功才开始倒计时）
const onSendCaptcha = async () => {
  // 仅校验邮箱
  errors.value.email = ''
  if (!email.value) {
    errors.value.email = 'E-mail is required'
    return
  }
  if (!isEmail(email.value)) {
    errors.value.email = 'Please enter a valid email address'
    return
  }
  if (sending.value) return
  try {
    const res = await get<ApiResp>('/slens/user/captcha/email', {
      params: {
        email: email.value,
        name: username.value || 'user'
      }
    })
    // 后端返回形如 { code:200, message:"ok" }
    const ok = res && (res.code === 200 || res.code === '200')
    if (ok) {
      startCountdown(30)
    } else {
      sending.value = false
      countdown.value = 0
      errors.value.email = res?.message || 'Failed to send captcha'
    }
  } catch (e) {
    sending.value = false
    countdown.value = 0
    errors.value.email = 'Failed to send captcha'
  }
}

const onSubmit = async (e: Event) => {
  e.preventDefault()
  if (!validateFields()) return
  try {
    const res = await post<ApiResp<{ id: number }>>('/slens/user/register', {
      email: email.value,
      username: username.value,
      password: password.value,
      captcha: captcha.value
    })
    const ok = res && (res.code === 200 || res.code === '200')
    if (ok) {
      router.push('/login')
    } else {
      // 将后端 message 映射为通用错误
      errors.value.captcha = res?.message || 'Register failed'
    }
  } catch (_) {
    errors.value.captcha = 'Captcha failed'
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
          <label class="tip">E-mail:
            <span v-if="errors.email" style="color:#e74c3c;font-size:12px">{{ errors.email }}</span>
          </label>
          <label><input id="email_enter" v-model="email" type="email" name="email" placeholder="Email your email address" checked></label>
          <label class="tip">Captcha:
            <span v-if="errors.captcha" style="color:#e74c3c;font-size:12px">{{ errors.captcha }}</span>
          </label>
          <div id="captcha">
            <input v-model="captcha" type="text" class="form-control" name="captcha" placeholder="6 characters">
            <button type="button" class="send_btn" id="send_captcha" @click="onSendCaptcha" :disabled="sending">
              {{ sending && countdown ? `${countdown}s` : 'Send' }}
            </button>
          </div>
          <label class="tip">Name:
            <span v-if="errors.username" style="color:#e74c3c;font-size:12px">{{ errors.username }}</span>
          </label>
          <label><input v-model="username" type="text" class="form-control" name="username" placeholder="2~18 characters"></label>
          <label class="tip">Create Password:
            <span v-if="errors.password" style="color:#e74c3c;font-size:12px">{{ errors.password }}</span>
          </label>
          <label><input v-model="password" type="password" class="mb-1 form-control" name="password"
                        placeholder="8+ characters"></label>
          <label class="tip">Enter Password Again:
            <span v-if="errors.passwordConfirm" style="color:#e74c3c;font-size:12px">{{ errors.passwordConfirm }}</span>
          </label>
          <label><input v-model="passwordConfirm" type="password" class="mb-5 form-control" name="password_confirm" placeholder="8+ characters"></label>
          <button type="submit" class="login_btn">Sign Up</button>
          <button type="reset" class="reset_btn">Reset</button>
          <div class="ls_prompt">
            Already have an account?
            <router-link to="/login" class="signin_link">Sign In!</router-link>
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
  margin: 3vh 7vh;
  padding: 2vh 3vh;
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
  -webkit-text-fill-color: transparent;
  text-shadow: 2px 2px 4px rgba(0, 0, 0, 0.2);
  margin-left: 2vh;
  cursor: default;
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

.login_btn:hover {
  background-color: #ec4e91;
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

#captcha {
  display: flex;
  flex-direction: row;
}

.send_btn {
  width: 40%;
  margin: 0 0.5vh 0 1vh;
  padding: 10px 0;
  border: none;
  border-radius: 8px;
  font-weight: bold;
  font-size: 1rem;
  background-color: #f59fc2;
  color: white;
  transition: background-color 0.3s ease;
}

.signin_link {
  color: #ffe17a;
  text-decoration: none;
  font-weight: bold;
  margin-left: 5px;
}

.signin_link:hover {
  color: #f59fc2;
}

#send_captcha {
  cursor: pointer;
}

#send_captcha:hover {
  background-color: #ec4e91;
}
</style>
