import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router/index.ts'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'

// 初始化样式文件
import '@/styles/var.scss'

const app = createApp(App)
const pinia = createPinia()

// 挂载全局状态，再挂载路由
app.use(pinia)
app.use(router)
app.use(ElementPlus)

// 根据路由 meta.title 设置页面标题
router.afterEach((to) => {
  if (to.meta.title) {
    document.title = to.meta.title as string;
  }
});

app.mount('#app');
