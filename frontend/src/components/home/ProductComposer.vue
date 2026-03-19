<template>
  <div class="composer-container">
    <div class="product-meta-panel">
      <div class="product-meta-grid">
        <input
          class="meta-input"
          :value="productMeta.name"
          @input="updateProductMeta('name', ($event.target as HTMLInputElement).value)"
          placeholder="商品名称，例如：便携随行榨汁杯"
          :disabled="loading"
        />
        <input
          class="meta-input"
          :value="productMeta.audience"
          @input="updateProductMeta('audience', ($event.target as HTMLInputElement).value)"
          placeholder="目标人群，例如：上班族 / 学生党"
          :disabled="loading"
        />
        <input
          class="meta-input"
          :value="productMeta.sellingPoints"
          @input="updateProductMeta('sellingPoints', ($event.target as HTMLInputElement).value)"
          placeholder="核心卖点，例如：轻便、静音、易清洗"
          :disabled="loading"
        />
        <input
          class="meta-input"
          :value="productMeta.style"
          @input="updateProductMeta('style', ($event.target as HTMLInputElement).value)"
          placeholder="风格偏好，例如：极简、清新、生活方式"
          :disabled="loading"
        />
      </div>
      <div class="product-meta-hint">
        上传商品参考图后，可结合商品信息生成更像电商详情页的商品详情大纲。
      </div>
    </div>

    <div class="composer-input-wrapper">
      <div class="search-icon-static">
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
          <path d="M21 21L16.65 16.65M19 11C19 15.4183 15.4183 19 11 19C6.58172 19 3 15.4183 3 11C3 6.58172 6.58172 3 11 3C15.4183 3 19 6.58172 19 11Z" stroke="#999" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
      </div>
      <textarea
        ref="textareaRef"
        :value="modelValue"
        @input="handleInput"
        class="composer-textarea"
        placeholder="输入商品定位或想突出的详情方向，例如：突出轻盈、防蓝光、佩戴舒适和参数信息..."
        @keydown.enter.prevent="handleEnter"
        :disabled="loading"
        rows="1"
      ></textarea>
    </div>

    <div v-if="uploadedImages.length > 0" class="uploaded-images-preview">
      <div
        v-for="(img, idx) in uploadedImages"
        :key="idx"
        class="uploaded-image-item"
      >
        <img :src="img.preview" :alt="`商品图片 ${idx + 1}`" />
        <button class="remove-image-btn" @click="removeImage(idx)">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <line x1="18" y1="6" x2="6" y2="18"></line>
            <line x1="6" y1="6" x2="18" y2="18"></line>
          </svg>
        </button>
      </div>
      <div class="upload-hint">这些图片将作为商品主体参考，用于生成更偏商品详情页风格的大纲和配图</div>
    </div>

    <div class="composer-toolbar">
      <div class="toolbar-left">
        <label class="tool-btn" :class="{ active: uploadedImages.length > 0 }" title="上传商品参考图">
          <input
            type="file"
            accept="image/*"
            multiple
            @change="handleImageUpload"
            :disabled="loading"
            style="display: none;"
          />
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <rect x="3" y="3" width="18" height="18" rx="2" ry="2"></rect>
            <circle cx="8.5" cy="8.5" r="1.5"></circle>
            <polyline points="21 15 16 10 5 21"></polyline>
          </svg>
          <span v-if="uploadedImages.length > 0" class="badge-count">{{ uploadedImages.length }}</span>
        </label>
      </div>
      <div class="toolbar-right">
        <button
          class="btn btn-primary generate-btn"
          @click="$emit('generate')"
          :disabled="!modelValue.trim() || loading"
        >
          <span v-if="loading" class="spinner-sm"></span>
          <span v-else>生成商品详情大纲</span>
        </button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onUnmounted } from 'vue'
import type { ProductMeta } from '../../stores/generator'

interface UploadedImage {
  file: File
  preview: string
}

const props = defineProps<{
  modelValue: string
  loading: boolean
  productMeta: ProductMeta
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: string): void
  (e: 'generate'): void
  (e: 'imagesChange', images: File[]): void
  (e: 'update:productMeta', value: ProductMeta): void
}>()

const textareaRef = ref<HTMLTextAreaElement | null>(null)
const uploadedImages = ref<UploadedImage[]>([])

function updateProductMeta(field: keyof ProductMeta, value: string) {
  emit('update:productMeta', {
    ...props.productMeta,
    [field]: value
  })
}

function handleInput(event: Event) {
  const target = event.target as HTMLTextAreaElement
  emit('update:modelValue', target.value)
  adjustHeight()
}

function handleEnter(e: KeyboardEvent) {
  if (e.shiftKey) return
  emit('generate')
}

function adjustHeight() {
  const el = textareaRef.value
  if (!el) return

  el.style.height = 'auto'
  const newHeight = Math.max(64, Math.min(el.scrollHeight, 200))
  el.style.height = newHeight + 'px'
}

function handleImageUpload(event: Event) {
  const target = event.target as HTMLInputElement
  if (!target.files) return

  const files = Array.from(target.files)
  files.forEach((file) => {
    if (uploadedImages.value.length >= 5) {
      return
    }
    const preview = URL.createObjectURL(file)
    uploadedImages.value.push({ file, preview })
  })

  emitImagesChange()
  target.value = ''
}

function removeImage(index: number) {
  const img = uploadedImages.value[index]
  URL.revokeObjectURL(img.preview)
  uploadedImages.value.splice(index, 1)
  emitImagesChange()
}

function emitImagesChange() {
  emit('imagesChange', uploadedImages.value.map(img => img.file))
}

function clearPreviews() {
  uploadedImages.value.forEach(img => URL.revokeObjectURL(img.preview))
  uploadedImages.value = []
}

onUnmounted(() => {
  clearPreviews()
})

defineExpose({
  clearPreviews
})
</script>

<style scoped>
.composer-container {
  background: white;
  border-radius: 16px;
  padding: 16px;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.08);
  border: 1px solid rgba(0, 0, 0, 0.06);
}

.product-meta-panel {
  margin-bottom: 16px;
  padding: 14px;
  border-radius: 12px;
  background: linear-gradient(180deg, rgba(255, 36, 66, 0.04), rgba(255, 36, 66, 0.02));
  border: 1px solid rgba(255, 36, 66, 0.08);
}

.product-meta-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.meta-input {
  width: 100%;
  border: 1px solid #eee;
  outline: none;
  border-radius: 10px;
  padding: 10px 12px;
  font-size: 14px;
  color: var(--text-main, #1a1a1a);
  background: white;
  transition: border-color 0.2s, box-shadow 0.2s;
}

.meta-input:focus {
  border-color: var(--primary, #ff2442);
  box-shadow: 0 0 0 3px rgba(255, 36, 66, 0.08);
}

.product-meta-hint {
  margin-top: 10px;
  font-size: 12px;
  color: var(--text-sub, #666);
}

.composer-input-wrapper {
  display: flex;
  align-items: flex-start;
  gap: 12px;
}

.search-icon-static {
  flex-shrink: 0;
  padding-top: 8px;
  color: #999;
}

.composer-textarea {
  flex: 1;
  border: none;
  outline: none;
  font-size: 16px;
  line-height: 1.6;
  resize: none;
  min-height: 44px;
  max-height: 200px;
  padding: 8px 0;
  font-family: inherit;
  color: var(--text-main, #1a1a1a);
}

.uploaded-images-preview {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
  margin: 16px 0;
}

.uploaded-image-item {
  position: relative;
  width: 72px;
  height: 72px;
  border-radius: 12px;
  overflow: hidden;
  border: 1px solid rgba(0, 0, 0, 0.06);
}

.uploaded-image-item img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.remove-image-btn {
  position: absolute;
  top: 4px;
  right: 4px;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  border: none;
  background: rgba(0, 0, 0, 0.55);
  color: white;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}

.upload-hint {
  width: 100%;
  font-size: 12px;
  color: var(--text-sub, #666);
}

.composer-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-top: 12px;
}

.toolbar-left,
.toolbar-right {
  display: flex;
  align-items: center;
}

.tool-btn {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 42px;
  height: 42px;
  border-radius: 12px;
  border: 1px solid rgba(0, 0, 0, 0.08);
  background: #fafafa;
  color: var(--text-sub, #666);
  cursor: pointer;
}

.tool-btn.active {
  color: var(--primary);
  border-color: rgba(255, 36, 66, 0.18);
  background: rgba(255, 36, 66, 0.05);
}

.badge-count {
  position: absolute;
  top: -4px;
  right: -4px;
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  border-radius: 999px;
  background: var(--primary);
  color: white;
  font-size: 11px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.generate-btn {
  min-width: 160px;
}
</style>
