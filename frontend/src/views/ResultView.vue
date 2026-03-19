<template>
  <div class="container">
    <div class="page-header">
      <div>
        <h1 class="page-title">{{ pageTitle }}</h1>
        <p class="page-subtitle">{{ pageSubtitle }}</p>
      </div>
      <div style="display: flex; gap: 12px;">
        <button class="btn" @click="startOver" style="background: white; border: 1px solid var(--border-color);">
          再来一篇
        </button>
        <button class="btn btn-primary" @click="downloadAll">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path><polyline points="7 10 12 15 17 10"></polyline><line x1="12" y1="15" x2="12" y2="3"></line></svg>
          一键下载
        </button>
      </div>
    </div>

    <div v-if="store.generationMode === 'product'" class="card product-result-banner">
      <div class="product-result-header">
        <div>
          <div class="product-result-label">商品模式</div>
          <div class="product-result-title">{{ store.productMeta.name || store.topic || '商品详情图已生成' }}</div>
        </div>
        <div class="product-result-tip">已生成适合商品展示、卖点说明、参数表达与材质细节呈现的商品详情图</div>
      </div>
      <div class="product-result-grid">
        <div class="product-result-item" v-if="store.productMeta.sellingPoints">
          <span class="item-label">核心卖点</span>
          <span class="item-value">{{ store.productMeta.sellingPoints }}</span>
        </div>
        <div class="product-result-item" v-if="store.productMeta.audience">
          <span class="item-label">目标人群</span>
          <span class="item-value">{{ store.productMeta.audience }}</span>
        </div>
        <div class="product-result-item" v-if="store.productMeta.style">
          <span class="item-label">风格偏好</span>
          <span class="item-value">{{ store.productMeta.style }}</span>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="grid-cols-4">
        <div v-for="image in store.images" :key="image.index" class="image-card group">
          <!-- Image Area -->
          <div
            v-if="image.url"
            style="position: relative; aspect-ratio: 3/4; overflow: hidden; cursor: pointer;"
            @click="viewImage(image.url)"
          >
            <img
              :src="image.url"
              :alt="`第 ${image.index + 1} 页`"
              style="width: 100%; height: 100%; object-fit: cover; transition: transform 0.3s;"
            />
            <!-- Regenerating Overlay -->
            <div v-if="regeneratingIndex === image.index" style="position: absolute; inset: 0; background: rgba(255,255,255,0.8); display: flex; flex-direction: column; align-items: center; justify-content: center; z-index: 10;">
               <div class="spinner" style="width: 24px; height: 24px; border-width: 2px; border-color: var(--primary); border-top-color: transparent;"></div>
               <span style="font-size: 12px; color: var(--primary); margin-top: 8px; font-weight: 600;">重绘中...</span>
            </div>

            <!-- Hover Overlay -->
            <div v-else style="position: absolute; inset: 0; background: rgba(0,0,0,0.3); opacity: 0; transition: opacity 0.2s; display: flex; align-items: center; justify-content: center; color: white; font-weight: 600;" class="hover-overlay">
              预览大图
            </div>
          </div>

          <!-- Action Bar -->
          <div style="padding: 12px; border-top: 1px solid #f0f0f0; display: flex; justify-content: space-between; align-items: center;">
            <span style="font-size: 12px; color: var(--text-sub);">Page {{ image.index + 1 }}</span>
            <div style="display: flex; gap: 8px;">
              <button
                style="border: none; background: none; color: var(--text-sub); cursor: pointer; display: flex; align-items: center;"
                title="重新生成此图"
                @click="handleRegenerate(image)"
                :disabled="regeneratingIndex === image.index"
              >
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M23 4v6h-6"></path><path d="M1 20v-6h6"></path><path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"></path></svg>
              </button>
              <button
                style="border: none; background: none; color: var(--primary); cursor: pointer; font-size: 12px;"
                @click="downloadOne(image)"
              >
                下载
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 标题、文案、标签生成区域 -->
    <ContentDisplay />
  </div>
</template>

<style scoped>
/* 确保图片预览区域正确填充 */
.image-card > div:first-child {
  flex: 1;
  display: flex;
  flex-direction: column;
}

.image-card:hover .hover-overlay {
  opacity: 1;
}
.image-card:hover img {
  transform: scale(1.05);
}

.product-result-banner {
  margin-bottom: 24px;
  border: 1px solid rgba(255, 36, 66, 0.1);
  background: linear-gradient(180deg, rgba(255, 36, 66, 0.04), rgba(255, 36, 66, 0.01));
}

.product-result-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
  margin-bottom: 16px;
}

.product-result-label {
  display: inline-flex;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  color: var(--primary);
  background: rgba(255, 36, 66, 0.08);
  margin-bottom: 8px;
}

.product-result-title {
  font-size: 22px;
  font-weight: 700;
  color: var(--text-main);
}

.product-result-tip {
  font-size: 13px;
  color: var(--text-sub);
}

.product-result-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 12px;
}

.product-result-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 12px 14px;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.92);
  border: 1px solid rgba(255, 36, 66, 0.06);
}

.item-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-sub);
}

.item-value {
  font-size: 14px;
  color: var(--text-main);
  line-height: 1.6;
}

@media (max-width: 768px) {
  .product-result-header {
    flex-direction: column;
    align-items: flex-start;
  }
}
</style>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useGeneratorStore } from '../stores/generator'
import { regenerateImage } from '../api'
import { useProviderForm } from '../composables/useProviderForm'
import ContentDisplay from '../components/result/ContentDisplay.vue'

const router = useRouter()
const store = useGeneratorStore()
const { getRuntimeConfig } = useProviderForm()
const regeneratingIndex = ref<number | null>(null)

const pageTitle = computed(() => {
  return store.generationMode === 'product' ? '商品详情图生成完成' : '创作完成'
})

const pageSubtitle = computed(() => {
  return store.generationMode === 'product'
    ? `恭喜！你的商品详情图已生成完毕，共 ${store.images.length} 张`
    : `恭喜！你的小红书图文已生成完毕，共 ${store.images.length} 张`
})

const viewImage = (url: string) => {
  const baseUrl = url.split('?')[0]
  window.open(baseUrl + '?thumbnail=false', '_blank')
}

const startOver = () => {
  const targetPath = store.generationMode === 'product' ? '/product' : '/xiaohongshu'
  store.reset()
  router.push(targetPath)
}

const downloadOne = (image: any) => {
  if (image.url) {
    const link = document.createElement('a')
    const baseUrl = image.url.split('?')[0]
    link.href = baseUrl + '?thumbnail=false'
    link.download = store.generationMode === 'product'
      ? `product_detail_page_${image.index + 1}.png`
      : `rednote_page_${image.index + 1}.png`
    link.click()
  }
}

const downloadAll = () => {
  if (store.recordId) {
    const link = document.createElement('a')
    link.href = `/api/history/${store.recordId}/download`
    link.click()
  } else {
    store.images.forEach((image, index) => {
      if (image.url) {
        setTimeout(() => {
          const link = document.createElement('a')
          const baseUrl = image.url.split('?')[0]
          link.href = baseUrl + '?thumbnail=false'
          link.download = store.generationMode === 'product'
            ? `product_detail_page_${image.index + 1}.png`
            : `rednote_page_${image.index + 1}.png`
          link.click()
        }, index * 300)
      }
    })
  }
}

const handleRegenerate = async (image: any) => {
  if (!store.taskId || regeneratingIndex.value !== null) return

  regeneratingIndex.value = image.index
  try {
    // Find the page content from outline
    const pageContent = store.outline.pages.find(p => p.index === image.index)
    if (!pageContent) {
       alert('无法找到对应页面的内容')
       return
    }

    // 构建上下文信息
    const context = {
      fullOutline: store.outline.raw || '',
      userTopic: store.topic || ''
    }

    const result = await regenerateImage(
      store.taskId,
      pageContent,
      true,
      context,
      store.userImageDataUrls,
      getRuntimeConfig()
    )
    if (result.success && result.image_url) {
       const newUrl = result.image_url
       store.updateImage(image.index, newUrl)
    } else {
       alert('重绘失败: ' + (result.error || '未知错误'))
    }
  } catch (e: any) {
    alert('重绘失败: ' + e.message)
  } finally {
    regeneratingIndex.value = null
  }
}
</script>
