import { createRouter, createWebHistory } from 'vue-router'
import HomeView from '../views/HomeView.vue'
import OutlineView from '../views/OutlineView.vue'
import GenerateView from '../views/GenerateView.vue'
import ResultView from '../views/ResultView.vue'
import HistoryView from '../views/HistoryView.vue'
import SettingsView from '../views/SettingsView.vue'

const homeAlias = {
  component: HomeView
}

const outlineAlias = {
  component: OutlineView
}

const generateAlias = {
  component: GenerateView
}

const resultAlias = {
  component: ResultView
}

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/',
      name: 'home',
      ...homeAlias
    },
    {
      path: '/xiaohongshu',
      name: 'xiaohongshu-home',
      ...homeAlias
    },
    {
      path: '/product',
      name: 'product-home',
      ...homeAlias
    },
    {
      path: '/outline',
      name: 'outline',
      ...outlineAlias
    },
    {
      path: '/xiaohongshu/outline',
      name: 'xiaohongshu-outline',
      ...outlineAlias
    },
    {
      path: '/product/outline',
      name: 'product-outline',
      ...outlineAlias
    },
    {
      path: '/generate',
      name: 'generate',
      ...generateAlias
    },
    {
      path: '/xiaohongshu/generate',
      name: 'xiaohongshu-generate',
      ...generateAlias
    },
    {
      path: '/product/generate',
      name: 'product-generate',
      ...generateAlias
    },
    {
      path: '/result',
      name: 'result',
      ...resultAlias
    },
    {
      path: '/xiaohongshu/result',
      name: 'xiaohongshu-result',
      ...resultAlias
    },
    {
      path: '/product/result',
      name: 'product-result',
      ...resultAlias
    },
    {
      path: '/history',
      name: 'history',
      component: HistoryView
    },
    {
      path: '/history/:id',
      name: 'history-detail',
      component: HistoryView
    },
    {
      path: '/settings',
      name: 'settings',
      component: SettingsView
    }
  ]
})

export default router
