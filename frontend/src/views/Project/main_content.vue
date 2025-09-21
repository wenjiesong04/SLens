<script setup lang="ts">
import {ref, watch, onMounted, onUnmounted} from 'vue'
import {useRoute, useRouter} from 'vue-router'

// Top process navigation (unified English version/consistent with requirements)
const navs = [
  { key: 'plan', text: 'Shooting Plan' },
  { key: 'generation', text: 'Screen Generation' },
  { key: 'board', text: 'Storyboard Production' },
  { key: 'storyboard', text: 'Storyboard Preview' },
] as const
const route = useRoute()
const router = useRouter()
type NavKey = 'plan' | 'board' | 'storyboard' | 'generation'
const activeNav = ref<NavKey>('plan')

// Sync with route ?tab=
const syncFromRoute = () => {
  const q = (route.query.tab as string) || 'plan'
  activeNav.value = (['plan', 'board', 'storyboard', 'generation'] as string[]).includes(q) ? q as NavKey : 'plan'
}
syncFromRoute()
watch(() => route.query.tab, syncFromRoute)

const handleNavClick = (key: NavKey) => {
  if (key === activeNav.value) return
  
  // 保持现有的查询参数，特别是 planId
  const query: any = { tab: key }
  if (route.query.planId) {
    query.planId = route.query.planId
  }
  
  router.push({ path: '/project', query })
}

// Handle project selection event
const handleProjectSwitch = (event: CustomEvent) => {
  const { project, targetTab } = event.detail
  console.log('Project switch event:', project, 'Target tab:', targetTab)
  
  // Switch to corresponding tab based on targetTab
  let tabKey: NavKey = 'plan'
  switch (targetTab) {
    case 'shooting_plan':
      tabKey = 'plan'
      break
    case 'screen_generation':
      tabKey = 'generation'
      break
    case 'storyboard_production':
      tabKey = 'board'
      break
    case 'storyboard_preview':
      tabKey = 'storyboard'
      break
    default:
      tabKey = 'plan'
  }
  
  // Switch to specified tab
  if (tabKey !== activeNav.value) {
    // 保持现有的查询参数，特别是 projectId
    const query: any = { tab: tabKey }
    if (route.query.projectId) {
      query.projectId = route.query.projectId
    }
    router.push({ path: '/project', query })
  }
  
  // Send project data to child components
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent('project:data:selected', {
      detail: { project: project }
    }))
  }
}

onMounted(() => {
  // Listen for project switch events
  if (typeof window !== 'undefined') {
    window.addEventListener('project:switch-tab', handleProjectSwitch as EventListener)
  }
})

onUnmounted(() => {
  // Clean up event listeners
  if (typeof window !== 'undefined') {
    window.removeEventListener('project:switch-tab', handleProjectSwitch as EventListener)
  }
})

</script>

<template>
  <div class="shoot-plan-page">
    <!-- Top process navigation -->
    <nav class="flow-nav" aria-label="Process navigation">
      <div class="flow-nav-item">
        <template v-for="(n, i) in navs" :key="n.key">
          <span class="flow-item" :class="{ active: n.key === activeNav }" @click="handleNavClick(n.key as any)">{{ n.text }}</span>
          <span v-if="i !== navs.length - 1" class="flow-sep">›</span>
        </template>
      </div>
    </nav>

    <!-- Plan card list (single column) -->
    <div v-if="activeNav === 'plan'" class="content_panel">
      <router-view name="shooting_plan"></router-view>
    </div>

    <div v-else-if="activeNav === 'generation'" class="content_panel">
      <router-view name="screen_generation"></router-view>
    </div>

    <div v-else-if="activeNav === 'board'" class="content_panel">
      <router-view name="storyboard_production"></router-view>
    </div>

    <div v-else-if="activeNav === 'storyboard'" class="content_panel">
      <router-view name="storyboard_preview"></router-view>
    </div>
  </div>

</template>

<style scoped>
.shoot-plan-page {
  min-height: 100%;
  background: #f5f6f8;
  border-radius: 15px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
}

/* Top process navigation */
.flow-nav {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  background-color: white;
  border-top-left-radius: 15px;
  border-top-right-radius: 15px;
}
.flow-nav-item {
  height: 55px;
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  gap: 1vh;
  cursor: pointer;
}
.flow-item {
  position: relative;
  padding: 10px 4px;
  font-size: 16px;
  color: #c2c7d1;
  font-weight: 600;
  border-radius: 5px;
}
.flow-item:hover {
  color: black;
  background-color: rgb(250, 220, 230) !important;
}
.flow-item.active {
  color: #2b2f36;
}
.flow-item.active::after {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  bottom: -6px;
  height: 3px;
  border-radius: 3px;
  background: #ffd84f;
}
.flow-sep {
  color: #d2d6de;
  font-size: 18px;
  line-height: 1;
  margin: 0 8px;
  cursor: default;
}

/* Card area */
.content_panel {
  margin: 2vh;
  display: flex;
  flex-direction: column;
  gap: 2vh;
  overflow: scroll;
}

</style>
