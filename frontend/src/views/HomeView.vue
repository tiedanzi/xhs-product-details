<template>
  <div class="container home-container">
    <ShowcaseBackground />

    <div class="hero-section">
      <div class="hero-content">
        <div class="brand-pill">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="margin-right: 6px;"><path d="m12 3-1.912 5.813a2 2 0 0 1-1.275 1.275L3 12l5.813 1.912a2 2 0 0 1 1.275 1.275L12 21l1.912-5.813a2 2 0 0 1 1.275-1.275L21 12l-5.813-1.912a2 2 0 0 1-1.275-1.275L12 3Z"/></svg>
          AI 驱动的红墨创作助手
        </div>
        <div class="platform-slogan">
          让传播不再需要门槛，让创作从未如此简单
        </div>
        <h1 class="page-title">{{ heroTitle }}</h1>
        <p class="page-subtitle">{{ heroSubtitle }}</p>
      </div>

      <div class="module-entry-layout">
        <div class="module-entry-column">
          <ModuleEntryCard
            badge="小红书图文"
            title="参考风格，生成图文"
            description="保留原来的玩法：上传参考图作为风格和氛围参考，再围绕主题生成适合小红书发布的图文页面。"
            :points="[
              '上传参考图作为风格灵感',
              '生成封面与内容页图文大纲',
              '适合继续生成小红书图文配图'
            ]"
            actionText="进入小红书图文模块"
            @select="switchMode('generic')"
          />
        </div>
        <div class="module-entry-column">
          <ModuleEntryCard
            badge="商品详情"
            title="聚焦商品细节与卖点"
            description="商品模式不再沿用小红书图文逻辑，而是独立生成适合商品展示、材质说明、功能亮点、参数信息和购买引导的商品详情图。"
            :points="[
              '上传商品主体参考图',
              '补充卖点、人群与风格偏好',
              '生成商品详情模块化页面'
            ]"
            actionText="进入商品详情模块"
            @select="switchMode('product')"
          />
        </div>
      </div>

      <div class="composer-panel">
        <div class="composer-panel-header">
          <div>
            <div class="composer-panel-label">当前模块</div>
            <div class="composer-panel-title">{{ activeModuleTitle }}</div>
          </div>
          <div class="composer-panel-tip">{{ activeModuleTip }}</div>
        </div>

        <XiaohongshuComposer
          v-if="store.generationMode === 'generic'"
          ref="xiaohongshuComposerRef"
          v-model="topic"
          :loading="loading"
          @generate="handleGenerate"
          @imagesChange="handleImagesChange"
        />

        <ProductComposer
          v-else
          ref="productComposerRef"
          v-model="topic"
          :loading="loading"
          :productMeta="store.productMeta"
          @generate="handleGenerate"
          @imagesChange="handleImagesChange"
          @update:productMeta="store.setProductMeta"
        />
      </div>
    </div>

    <div class="page-footer">
      <div class="footer-tip">
        配置不成功？访问 <a href="https://redink.top" target="_blank" rel="noopener noreferrer">redink.top</a> 官方站点即刻体验
      </div>
      <div class="footer-copyright">
        © 2025 <a href="https://github.com/HisMax/RedInk" target="_blank" rel="noopener noreferrer">RedInk</a> by 默子 (Histone)
      </div>
      <div class="footer-license">
        Licensed under <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/" target="_blank" rel="noopener noreferrer">CC BY-NC-SA 4.0</a>
      </div>
    </div>

    <div v-if="error" class="error-toast">
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"></circle><line x1="12" y1="8" x2="12" y2="12"></line><line x1="12" y1="16" x2="12.01" y2="16"></line></svg>
      {{ error }}
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useGeneratorStore } from '../stores/generator'
import { generateOutline, createHistory } from '../api'
import { useProviderForm } from '../composables/useProviderForm'
import ShowcaseBackground from '../components/home/ShowcaseBackground.vue'
import ModuleEntryCard from '../components/home/ModuleEntryCard.vue'
import XiaohongshuComposer from '../components/home/XiaohongshuComposer.vue'
import ProductComposer from '../components/home/ProductComposer.vue'

const router = useRouter()
const store = useGeneratorStore()
const { getRuntimeConfig } = useProviderForm()

const topic = ref(store.topic)
const loading = ref(false)
const error = ref('')
const uploadedImageFiles = ref<File[]>([])
const xiaohongshuComposerRef = ref<InstanceType<typeof XiaohongshuComposer> | null>(null)
const productComposerRef = ref<InstanceType<typeof ProductComposer> | null>(null)

const heroTitle = computed(() => {
  return store.generationMode === 'product' ? '商品详情灵感一触即发' : '小红书图文灵感一触即发'
})

const heroSubtitle = computed(() => {
  return store.generationMode === 'product'
    ? '上传商品参考图并补充卖点信息，让 AI 帮你生成更像电商详情页的商品模块与展示图'
    : '上传参考图作为风格灵感，让 AI 帮你生成小红书图文大纲与配图'
})

const activeModuleTitle = computed(() => {
  return store.generationMode === 'product' ? '商品详情模块' : '小红书图文模块'
})

const activeModuleTip = computed(() => {
  return store.generationMode === 'product'
    ? '聚焦商品主体、材质、功能、参数、细节和购买引导'
    : '保留参考图驱动的小红书图文创作流程'
})

function switchMode(mode: 'generic' | 'product') {
  if (store.generationMode === mode) {
    return
  }

  store.reset()
  store.setGenerationMode(mode)
  topic.value = ''
  uploadedImageFiles.value = []
  error.value = ''
  xiaohongshuComposerRef.value?.clearPreviews()
  productComposerRef.value?.clearPreviews()
}

function handleImagesChange(images: File[]) {
  uploadedImageFiles.value = images
}

function fileToDataUrl(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(reader.result as string)
    reader.onerror = () => reject(new Error(`读取图片失败: ${file.name}`))
    reader.readAsDataURL(file)
  })
}

async function filesToDataUrls(files: File[]): Promise<string[]> {
  return Promise.all(files.map(file => fileToDataUrl(file)))
}

function buildOutlineTopic(): string {
  const baseTopic = topic.value.trim()
  if (store.generationMode !== 'product') {
    return baseTopic
  }

  const productInfo = [
    store.productMeta.name && `商品名称：${store.productMeta.name}`,
    store.productMeta.sellingPoints && `核心卖点：${store.productMeta.sellingPoints}`,
    store.productMeta.audience && `目标人群：${store.productMeta.audience}`,
    store.productMeta.style && `风格偏好：${store.productMeta.style}`
  ].filter(Boolean)

  if (productInfo.length === 0) {
    return `商品详情创作主题：${baseTopic}`
  }

  return [
    `商品详情创作主题：${baseTopic}`,
    ...productInfo
  ].join('\n')
}

async function handleGenerate() {
  if (!topic.value.trim()) return

  const imageFiles = uploadedImageFiles.value
  if (store.generationMode === 'product' && imageFiles.length === 0) {
    error.value = '商品详情模式至少需要上传 1 张商品参考图，才能保证生成结果与实物一致'
    return
  }

  loading.value = true
  error.value = ''

  try {
    const outlineTopic = buildOutlineTopic()
    const imageDataUrls = imageFiles.length > 0 ? await filesToDataUrls(imageFiles) : []

    const result = await generateOutline(
      outlineTopic,
      imageFiles.length > 0 ? imageFiles : undefined,
      getRuntimeConfig(),
      store.generationMode
    )

    if (result.success && result.pages) {
      store.setTopic(topic.value.trim())
      store.setOutline(result.outline || '', result.pages)
      store.userImages = imageFiles.length > 0 ? imageFiles : []
      store.setUserImageDataUrls(imageDataUrls)

      try {
        const historyResult = await createHistory(
          topic.value.trim(),
          {
            raw: result.outline || '',
            pages: result.pages
          },
          undefined,
          {
            generation_mode: store.generationMode,
            product_meta: store.generationMode === 'product' ? store.productMeta : undefined,
            reference_images: imageDataUrls
          }
        )

        if (historyResult.success && historyResult.record_id) {
          store.setRecordId(historyResult.record_id)
        } else {
          console.error('创建历史记录失败:', historyResult.error || '未知错误')
          store.setRecordId(null)
        }
      } catch (err: any) {
        console.error('创建历史记录异常:', err.message || err)
        store.setRecordId(null)
      }

      xiaohongshuComposerRef.value?.clearPreviews()
      productComposerRef.value?.clearPreviews()
      uploadedImageFiles.value = []

      router.push(store.generationMode === 'product' ? '/product/outline' : '/xiaohongshu/outline')
    } else {
      error.value = result.error || '生成大纲失败'
    }
  } catch (err: any) {
    error.value = err.message || '网络错误，请重试'
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.home-container {
  max-width: 1200px;
  padding-top: 10px;
  position: relative;
  z-index: 1;
}

.hero-section {
  text-align: center;
  margin-bottom: 40px;
  padding: 50px 60px;
  animation: fadeIn 0.6s ease-out;
  background: rgba(255, 255, 255, 0.95);
  border-radius: 24px;
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.06);
  backdrop-filter: blur(10px);
}

.hero-content {
  margin-bottom: 36px;
}

.brand-pill {
  display: inline-block;
  padding: 6px 16px;
  background: rgba(255, 36, 66, 0.08);
  color: var(--primary);
  border-radius: 100px;
  font-size: 13px;
  font-weight: 600;
  margin-bottom: 20px;
  letter-spacing: 0.5px;
}

.platform-slogan {
  font-size: 20px;
  font-weight: 600;
  color: var(--text-main);
  margin-bottom: 24px;
  line-height: 1.6;
  letter-spacing: 0.5px;
}

.page-subtitle {
  font-size: 16px;
  color: var(--text-sub);
  margin-top: 12px;
}

.module-entry-layout {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
  margin-bottom: 22px;
  text-align: left;
}

.module-entry-column {
  display: flex;
}

.composer-panel {
  margin-top: 12px;
  text-align: left;
}

.composer-panel-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
  margin-bottom: 14px;
}

.composer-panel-label {
  display: inline-flex;
  align-items: center;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  color: var(--primary);
  background: rgba(255, 36, 66, 0.08);
  margin-bottom: 8px;
}

.composer-panel-title {
  font-size: 24px;
  font-weight: 700;
  color: var(--text-main);
}

.composer-panel-tip {
  font-size: 13px;
  color: var(--text-sub);
  max-width: 320px;
  text-align: right;
  line-height: 1.6;
}

.page-footer {
  text-align: center;
  padding: 24px 0 16px;
  margin-top: 20px;
}

.footer-copyright {
  font-size: 15px;
  color: #333;
  font-weight: 500;
  margin-bottom: 6px;
}

.footer-copyright a {
  color: var(--primary);
  text-decoration: none;
  font-weight: 600;
}

.footer-copyright a:hover {
  text-decoration: underline;
}

.footer-license {
  font-size: 13px;
  color: #999;
}

.footer-license a {
  color: #666;
  text-decoration: none;
}

.footer-license a:hover {
  color: var(--primary);
}

.footer-tip {
  font-size: 14px;
  color: #666;
  margin-bottom: 12px;
}

.footer-tip a {
  color: var(--primary);
  text-decoration: none;
  font-weight: 600;
}

.footer-tip a:hover {
  text-decoration: underline;
}

.error-toast {
  position: fixed;
  bottom: 32px;
  left: 50%;
  transform: translateX(-50%);
  background: #FF4D4F;
  color: white;
  padding: 12px 24px;
  border-radius: 50px;
  box-shadow: 0 8px 24px rgba(255, 77, 79, 0.3);
  display: flex;
  align-items: center;
  gap: 8px;
  z-index: 1000;
  animation: slideUp 0.3s ease-out;
}

@keyframes fadeIn {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
}

@keyframes slideUp {
  from { opacity: 0; transform: translateY(20px); }
  to { opacity: 1; transform: translateY(0); }
}

@media (max-width: 900px) {
  .hero-section {
    padding: 32px 20px;
  }

  .module-entry-layout {
    grid-template-columns: 1fr;
  }

  .composer-panel-header {
    flex-direction: column;
    align-items: flex-start;
  }

  .composer-panel-tip {
    max-width: none;
    text-align: left;
  }
}
</style>
